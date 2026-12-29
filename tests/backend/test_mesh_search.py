"""Integration tests for MeSH broader matching, ranking, metadata API, and saved searches (FR-S01)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.security import hash_password
from backend.app.main import create_app
from backend.app.models.entities import Patient, Trial, TrialSite, User
from backend.app.services.trial_search import compute_fit_score


@pytest.fixture()
def mesh_env():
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
            full_name="Test Coordinator",
            hashed_password=hash_password("coord-pass-123"),
            role="standard",
        )
        db.add(u)
        db.flush()

        p_t2dm = Patient(
            external_code="SYN-PT-M01",
            display_name="T2DM Synonym Patient",
            age=54,
            sex="MALE",
            diagnoses=["T2DM"],
            country="India",
            latitude=19.076,
            longitude=72.8777,
            lab_flags={"hba1c_pct": 8.1},
            is_synthetic=True,
            created_by=u.id,
        )
        p_resp = Patient(
            external_code="SYN-PT-M02",
            display_name="Respiratory Broad Patient",
            age=45,
            sex="FEMALE",
            diagnoses=["Respiratory Tract Diseases"],
            country="India",
            latitude=26.8467,
            longitude=80.9462,
            lab_flags={"fev1_pct_predicted": 72},
            is_synthetic=True,
            created_by=u.id,
        )
        db.add_all([p_t2dm, p_resp])

        trials = [
            Trial(
                nct_id="NCT90000101",
                brief_title="Phase 3 Severe Asthma Trial",
                overall_status="RECRUITING",
                phases="PHASE3",
                primary_phase="PHASE3",
                conditions="Asthma",
                primary_condition="Asthma",
                mesh_terms=[{"id": "D001249", "term": "Asthma", "source": "ctgov"}],
                mesh_ancestors=[
                    {"id": "D001982", "term": "Bronchial Diseases"},
                    {"id": "D012140", "term": "Respiratory Tract Diseases"},
                ],
                mesh_ids=["D001249", "D001982", "D012140"],
                min_age_years=18.0,
                max_age_years=75.0,
                sex="ALL",
                ingestion_date="2026-12-29",
            ),
            Trial(
                nct_id="NCT90000102",
                brief_title="Phase 3 Oral GLP-1 Trial",
                overall_status="RECRUITING",
                phases="PHASE3",
                primary_phase="PHASE3",
                conditions="Type 2 Diabetes",
                primary_condition="Type 2 Diabetes",
                mesh_terms=[
                    {"id": "D003924", "term": "Diabetes Mellitus, Type 2", "source": "ctgov"}
                ],
                mesh_ancestors=[
                    {"id": "D003920", "term": "Diabetes Mellitus"},
                    {"id": "D008659", "term": "Metabolic Diseases"},
                ],
                mesh_ids=["D003920", "D003924", "D008659"],
                min_age_years=40.0,
                max_age_years=80.0,
                sex="ALL",
                ingestion_date="2026-12-29",
            ),
            Trial(
                nct_id="NCT90000103",
                brief_title="Phase 3 HER2-Negative Breast Cancer Study",
                overall_status="RECRUITING",
                phases="PHASE3",
                primary_phase="PHASE3",
                conditions="Breast Cancer",
                primary_condition="Breast Cancer",
                mesh_terms=[
                    {"id": "D001943", "term": "Breast Neoplasms", "source": "taxonomy"}
                ],
                mesh_ancestors=[{"id": "D009369", "term": "Neoplasms"}],
                mesh_ids=["D001943", "D009369"],
                min_age_years=18.0,
                max_age_years=75.0,
                sex="FEMALE",
                ingestion_date="2026-12-29",
            ),
        ]
        db.add_all(trials)
        db.add_all(
            [
                TrialSite(
                    nct_id="NCT90000101",
                    site_index=1,
                    facility="Lucknow Chest Institute",
                    city="Lucknow",
                    country="India",
                    site_status="RECRUITING",
                    latitude=26.8467,
                    longitude=80.9462,
                ),
                TrialSite(
                    nct_id="NCT90000102",
                    site_index=1,
                    facility="Mumbai Endocrine Clinic",
                    city="Mumbai",
                    country="India",
                    site_status="RECRUITING",
                    latitude=19.076,
                    longitude=72.8777,
                ),
                TrialSite(
                    nct_id="NCT90000103",
                    site_index=1,
                    facility="London Oncology Unit",
                    city="London",
                    country="United Kingdom",
                    site_status="RECRUITING",
                    latitude=51.5072,
                    longitude=-0.1276,
                ),
            ]
        )
        db.commit()
        p_t2dm_id = p_t2dm.id
        p_resp_id = p_resp.id

    app = create_app()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc, p_t2dm_id, p_resp_id


def _auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/auth/login",
        data={"username": "coord@test.local", "password": "coord-pass-123"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_mesh_synonym_ancestor_and_id_search(mesh_env) -> None:
    client, p_t2dm_id, p_resp_id = mesh_env
    headers = _auth_headers(client)

    # Synonym "T2DM": off -> 0 hits, on -> NCT90000102 with mesh_synonym
    off = client.get("/trials/search?condition=T2DM&expand_mesh=false", headers=headers)
    assert off.status_code == 200
    assert off.json()["meta"]["total"] == 0
    assert off.json()["mesh_expansion"] is None

    on = client.get("/trials/search?condition=T2DM&expand_mesh=true", headers=headers)
    assert on.status_code == 200
    data = on.json()
    assert data["meta"]["total"] == 1
    assert data["search_time_ms"] < 2000  # AC-03
    assert data["items"][0]["nct_id"] == "NCT90000102"
    assert data["items"][0]["match_type"] == "mesh_synonym"
    assert data["mesh_expansion"]["descriptor_ids"] == ["D003924"]

    # Broader ancestor category -> matches Asthma via mesh_hierarchy
    hier = client.get(
        "/trials/search?condition=Respiratory%20Tract%20Diseases&expand_mesh=true",
        headers=headers,
    )
    assert hier.status_code == 200
    assert hier.json()["meta"]["total"] == 1
    assert hier.json()["items"][0]["nct_id"] == "NCT90000101"
    assert hier.json()["items"][0]["match_type"] == "mesh_hierarchy"
    assert "D012140" in hier.json()["mesh_expansion"]["hierarchy_ids"]

    # MeSH ID in free-text query q=D001943
    by_id = client.get("/trials/search?q=D001943&expand_mesh=true", headers=headers)
    assert by_id.status_code == 200
    assert by_id.json()["meta"]["total"] == 1
    assert by_id.json()["items"][0]["nct_id"] == "NCT90000103"
    assert by_id.json()["items"][0]["match_type"] == "mesh_synonym"

    # Patient with diagnosis="T2DM" scores higher via mesh_synonym than non-matching trial
    ranked_t2 = client.get(
        f"/trials/search?patient_id={p_t2dm_id}&expand_mesh=true",
        headers=headers,
    ).json()["items"]
    assert ranked_t2[0]["nct_id"] == "NCT90000102"
    assert ranked_t2[0]["match_type"] == "mesh_synonym"
    assert ranked_t2[0]["score_breakdown"]["condition_match"] == 46.0

    # Patient with diagnosis="Respiratory Tract Diseases" ranks Asthma via mesh_hierarchy
    ranked_resp = client.get(
        f"/trials/search?patient_id={p_resp_id}&expand_mesh=true",
        headers=headers,
    ).json()["items"]
    assert ranked_resp[0]["nct_id"] == "NCT90000101"
    assert ranked_resp[0]["match_type"] == "mesh_hierarchy"
    assert ranked_resp[0]["score_breakdown"]["condition_match"] == 40.0


def test_mesh_scoring_precedence_and_non_demographic_invariance() -> None:
    trial = SimpleNamespace(
        primary_condition="Type 2 Diabetes",
        conditions="Type 2 Diabetes",
        primary_phase="PHASE3",
        mesh_terms=[{"id": "D003924", "term": "Diabetes Mellitus, Type 2", "source": "ctgov"}],
        mesh_ancestors=[{"id": "D003920", "term": "Diabetes Mellitus"}],
        mesh_ids=["D003920", "D003924"],
    )
    p_exact = SimpleNamespace(age=50, sex="FEMALE", diagnoses=["Type 2 Diabetes"], lab_flags={})
    p_syn_f = SimpleNamespace(age=50, sex="FEMALE", diagnoses=["T2DM"], lab_flags={})
    p_syn_m = SimpleNamespace(age=72, sex="MALE", diagnoses=["T2DM"], lab_flags={})
    p_hier = SimpleNamespace(age=50, sex="FEMALE", diagnoses=["Diabetes Mellitus"], lab_flags={})

    s_exact, b_exact = compute_fit_score(trial, p_exact, distance_km=10.0, expand_mesh=True)
    s_syn_f, b_syn_f = compute_fit_score(trial, p_syn_f, distance_km=10.0, expand_mesh=True)
    s_syn_m, b_syn_m = compute_fit_score(trial, p_syn_m, distance_km=10.0, expand_mesh=True)
    s_hier, b_hier = compute_fit_score(trial, p_hier, distance_km=10.0, expand_mesh=True)

    assert b_exact["condition_match"] == 50.0
    assert b_syn_f["condition_match"] == 46.0
    assert b_hier["condition_match"] == 40.0
    assert s_exact > s_syn_f > s_hier
    # Strictly non-demographic: age/sex never alters fit score
    assert s_syn_f == s_syn_m
    assert b_syn_f == b_syn_m


def test_mesh_metadata_detail_and_saved_search_persistence(mesh_env) -> None:
    client, _, _ = mesh_env

    # Auth required on /trials/meta/mesh
    assert client.get("/trials/meta/mesh?q=asthma").status_code == 401

    headers = _auth_headers(client)
    meta_mesh = client.get("/trials/meta/mesh?q=high%20blood%20pressure", headers=headers)
    assert meta_mesh.status_code == 200
    assert any(item["id"] == "D006973" for item in meta_mesh.json())

    filters = client.get("/trials/meta/filters", headers=headers)
    assert filters.status_code == 200
    assert any(cat["id"] == "D012140" for cat in filters.json()["mesh_categories"])

    detail = client.get("/trials/NCT90000101", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["mesh_terms"][0]["id"] == "D001249"
    assert any(a["id"] == "D012140" for a in detail.json()["mesh_ancestors"])

    # Saved search keeps expand_mesh=True and finds synonym match on run
    created = client.post(
        "/saved-searches",
        json={
            "name": "T2DM MeSH Watch",
            "filters": {"condition": "T2DM", "expand_mesh": True},
        },
        headers=headers,
    )
    assert created.status_code == 201
    assert created.json()["filters"]["expand_mesh"] is True

    run = client.post(f"/saved-searches/{created.json()['id']}/run", headers=headers)
    assert run.status_code == 200
    assert run.json()["meta"]["total"] == 1
    assert run.json()["items"][0]["nct_id"] == "NCT90000102"
