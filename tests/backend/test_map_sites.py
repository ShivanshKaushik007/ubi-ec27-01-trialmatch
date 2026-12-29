"""Integration tests for GET /trials/map-sites endpoint (FR-S02)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.security import hash_password
from backend.app.main import create_app
from backend.app.models.entities import Patient, Trial, TrialSite, User


@pytest.fixture()
def map_env():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        u = User(
            email="coord@test.local",
            full_name="Map Coordinator",
            hashed_password=hash_password("coord-pass-123"),
            role="standard",
        )
        db.add(u)
        db.flush()

        p_lucknow = Patient(
            external_code="SYN-PT-MAP1",
            display_name="Lucknow Asthma Patient",
            age=42,
            sex="FEMALE",
            diagnoses=["Asthma"],
            city="Lucknow",
            country="India",
            latitude=26.8467,
            longitude=80.9462,
            lab_flags={"fev1_pct_predicted": 70},
            is_synthetic=True,
            created_by=u.id,
        )
        p_no_coords = Patient(
            external_code="SYN-PT-MAP2",
            display_name="No Coords Patient",
            age=50,
            sex="MALE",
            diagnoses=["Type 2 Diabetes"],
            city=None,
            country="India",
            latitude=None,
            longitude=None,
            lab_flags={},
            is_synthetic=True,
            created_by=u.id,
        )
        db.add_all([p_lucknow, p_no_coords])

        db.add_all(
            [
                Trial(
                    nct_id="NCT91000001",
                    brief_title="Phase 3 Severe Asthma India & US",
                    overall_status="RECRUITING",
                    phases="PHASE3",
                    primary_phase="PHASE3",
                    conditions="Asthma",
                    primary_condition="Asthma",
                    mesh_terms=[{"id": "D001249", "term": "Asthma", "source": "ctgov"}],
                    mesh_ancestors=[{"id": "D012140", "term": "Respiratory Tract Diseases"}],
                    mesh_ids=["D001249", "D012140"],
                    min_age_years=18.0,
                    max_age_years=75.0,
                    sex="ALL",
                    enrollment_count=400,
                    ingestion_date="2026-12-30",
                ),
                Trial(
                    nct_id="NCT91000002",
                    brief_title="Phase 3 Type 2 Diabetes Oral Therapy",
                    overall_status="RECRUITING",
                    phases="PHASE3",
                    primary_phase="PHASE3",
                    conditions="Type 2 Diabetes",
                    primary_condition="Type 2 Diabetes",
                    mesh_terms=[
                        {"id": "D003924", "term": "Diabetes Mellitus, Type 2", "source": "ctgov"}
                    ],
                    mesh_ancestors=[{"id": "D003920", "term": "Diabetes Mellitus"}],
                    mesh_ids=["D003920", "D003924"],
                    min_age_years=40.0,
                    max_age_years=80.0,
                    sex="MALE",
                    enrollment_count=250,
                    ingestion_date="2026-12-30",
                ),
            ]
        )
        db.add_all(
            [
                TrialSite(
                    nct_id="NCT91000001",
                    site_index=1,
                    facility="Lucknow Chest Institute",
                    city="Lucknow",
                    country="India",
                    site_status="RECRUITING",
                    latitude=26.8467,
                    longitude=80.9462,
                ),
                TrialSite(
                    nct_id="NCT91000001",
                    site_index=2,
                    facility="Boston Respiratory Center",
                    city="Boston",
                    country="United States",
                    site_status="RECRUITING",
                    latitude=42.3601,
                    longitude=-71.0589,
                ),
                TrialSite(
                    nct_id="NCT91000001",
                    site_index=3,
                    facility="Ungeocoded Clinic",
                    city="Jaipur",
                    country="India",
                    site_status="RECRUITING",
                    latitude=None,
                    longitude=None,
                ),
                TrialSite(
                    nct_id="NCT91000002",
                    site_index=1,
                    facility="Mumbai Endocrine Site",
                    city="Mumbai",
                    country="India",
                    site_status="RECRUITING",
                    latitude=19.076,
                    longitude=72.8777,
                ),
            ]
        )
        db.commit()
        p_lucknow_id = p_lucknow.id
        p_no_coords_id = p_no_coords.id

    app = create_app()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc, TestingSession, p_lucknow_id, p_no_coords_id


def _auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/auth/login",
        data={"username": "coord@test.local", "password": "coord-pass-123"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_map_sites_route_precedence_auth_and_openapi(map_env) -> None:
    client, _, _, _ = map_env

    # OpenAPI schema documents /trials/map-sites (AC-10)
    paths = client.get("/openapi.json").json()["paths"]
    assert "/trials/map-sites" in paths

    # Unauthenticated -> 401
    assert client.get("/trials/map-sites").status_code == 401

    headers = _auth_headers(client)
    resp = client.get("/trials/map-sites", headers=headers)
    # Must NOT be shadowed by GET /trials/{nct_id} (which would return 404)
    assert resp.status_code == 200
    assert "X-Search-Time-Ms" in resp.headers
    data = resp.json()
    assert data["total_matching_sites"] == 4
    assert data["mappable_sites"] == 3
    assert data["missing_coords_count"] == 1
    assert data["truncated"] is False
    assert data["query_time_ms"] < 2000  # AC-03
    assert data["patient_location"] is None
    assert all(item["facility"] != "Ungeocoded Clinic" for item in data["items"])


def test_map_sites_filters_mesh_patient_and_truncation(map_env) -> None:
    client, _, p_lucknow_id, p_no_coords_id = map_env
    headers = _auth_headers(client)

    # MeSH synonym parity with /trials/search
    mesh_resp = client.get(
        "/trials/map-sites?condition=T2DM&expand_mesh=true",
        headers=headers,
    )
    assert mesh_resp.status_code == 200
    mesh_data = mesh_resp.json()
    assert mesh_data["mappable_sites"] == 1
    assert mesh_data["items"][0]["nct_id"] == "NCT91000002"
    assert mesh_data["items"][0]["match_type"] == "mesh_synonym"
    assert mesh_data["mesh_expansion"]["descriptor_ids"] == ["D003924"]

    # Patient location + fit score + protocol_eligible parity
    pt_resp = client.get(
        f"/trials/map-sites?patient_id={p_lucknow_id}&limit=2",
        headers=headers,
    )
    assert pt_resp.status_code == 200
    pt_data = pt_resp.json()
    assert pt_data["patient_location"] == {
        "city": "Lucknow",
        "country": "India",
        "latitude": 26.8467,
        "longitude": 80.9462,
    }
    assert pt_data["truncated"] is True
    assert pt_data["mappable_sites"] == 3
    assert len(pt_data["items"]) == 2
    # Highest-fit & closest site (Lucknow Asthma) ranks first
    assert pt_data["items"][0]["facility"] == "Lucknow Chest Institute"
    assert pt_data["items"][0]["distance_km"] == 0.0
    assert pt_data["items"][0]["protocol_eligible"] is True

    # Patient without coords -> patient_location is None
    no_coords = client.get(
        f"/trials/map-sites?patient_id={p_no_coords_id}",
        headers=headers,
    )
    assert no_coords.status_code == 200
    assert no_coords.json()["patient_location"] is None

    # Unknown patient -> 404
    assert client.get("/trials/map-sites?patient_id=99999", headers=headers).status_code == 404


def test_map_sites_bbox_filtering_and_validation(map_env) -> None:
    client, _, _, _ = map_env
    headers = _auth_headers(client)

    # Bounding box covering India only (excludes Boston, US)
    india = client.get(
        "/trials/map-sites?bbox=68.0,6.0,98.0,36.0",
        headers=headers,
    )
    assert india.status_code == 200
    india_data = india.json()
    assert india_data["mappable_sites"] == 2
    assert india_data["missing_coords_count"] == 1
    assert {i["city"] for i in india_data["items"]} == {"Lucknow", "Mumbai"}

    # Invalid bbox payloads -> 422
    for bad in [
        "10,20,30",
        "a,b,c,d",
        "80,20,70,30",  # min_lon >= max_lon
        "70,40,80,30",  # min_lat >= max_lat
        "-190,10,10,20",  # out-of-range longitude
        "10,-95,20,20",  # out-of-range latitude
        "nan,10,20,20",
    ]:
        resp = client.get(f"/trials/map-sites?bbox={bad}", headers=headers)
        assert resp.status_code == 422, f"Expected 422 for bbox={bad}, got {resp.status_code}"


def test_map_sites_server_side_clustering(map_env) -> None:
    client, SessionLocal, p_lucknow_id, _ = map_env
    # Add a second site in the same 12-degree cell as Lucknow (26.85, 80.95) for NCT91000002 (ineligible for female patient)
    with SessionLocal() as db:
        db.add(
            TrialSite(
                nct_id="NCT91000002",
                site_index=2,
                facility="Kanpur Endocrine Annex",
                city="Kanpur",
                country="India",
                site_status="RECRUITING",
                latitude=26.4499,
                longitude=80.3319,
            )
        )
        db.commit()

    headers = _auth_headers(client)

    # At zoom=2 (cell_deg=12.0) with limit=1 (forces clustering since 4 mappable sites > 1):
    # Lucknow + Kanpur fall in cell (2, 6), while Mumbai (1, 6) and Boston (3, -6) pass through as single pins.
    clustered = client.get(
        f"/trials/map-sites?patient_id={p_lucknow_id}&zoom=2&limit=1",
        headers=headers,
    )
    assert clustered.status_code == 200
    data = clustered.json()
    assert data["mode"] == "clusters"
    assert data["zoom"] == 2
    assert data["cell_deg"] == 12.0
    assert data["truncated"] is False
    assert data["mappable_sites"] == 4
    assert data["missing_coords_count"] == 1
    # Conservation invariant: 100% of mappable sites accounted for
    assert sum(c["site_count"] for c in data["clusters"]) + len(data["items"]) == 4
    assert len(data["clusters"]) == 1
    c0 = data["clusters"][0]
    assert c0["site_count"] == 2
    assert c0["trial_count"] == 2
    assert c0["eligible_count"] == 1
    assert c0["ineligible_count"] == 1
    assert len(c0["bounds"]) == 4
    assert c0["bounds"][0] <= c0["bounds"][2]
    assert c0["bounds"][1] <= c0["bounds"][3]
    assert {i["city"] for i in data["items"]} == {"Boston", "Mumbai"}

    # zoom >= 10 always returns exact pins (`mode='sites'`)
    detail = client.get(
        f"/trials/map-sites?patient_id={p_lucknow_id}&zoom=10&limit=1",
        headers=headers,
    )
    assert detail.status_code == 200
    assert detail.json()["mode"] == "sites"
    assert detail.json()["clusters"] == []
    assert detail.json()["truncated"] is True

    # cluster=false overrides clustering even at low zoom
    raw = client.get("/trials/map-sites?zoom=2&limit=1&cluster=false", headers=headers)
    assert raw.status_code == 200
    assert raw.json()["mode"] == "sites"
    assert raw.json()["clusters"] == []
    assert raw.json()["truncated"] is True

