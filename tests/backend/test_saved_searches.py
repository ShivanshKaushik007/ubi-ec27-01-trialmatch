"""Integration tests for Saved Searches CRUD, owner isolation, and delta rerun (FR-G01)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.security import hash_password
from backend.app.main import create_app
from backend.app.models.entities import Patient, PipelineRun, Trial, TrialSite, User


@pytest.fixture()
def ss_env():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    old_ts = datetime.now(timezone.utc) - timedelta(days=10)
    with TestingSession() as db:
        u1 = User(
            email="coord@test.local",
            full_name="Coordinator One",
            hashed_password=hash_password("coord-pass-123"),
            role="standard",
        )
        u2 = User(
            email="approver@test.local",
            full_name="Approver Two",
            hashed_password=hash_password("approver-pass-123"),
            role="approver",
        )
        db.add_all([u1, u2])
        db.flush()

        p = Patient(
            external_code="SYN-PT-SS1",
            display_name="Saved Search Patient",
            age=48,
            sex="FEMALE",
            diagnoses=["Asthma"],
            country="India",
            latitude=26.8467,
            longitude=80.9462,
            lab_flags={"fev1_pct_predicted": 70},
            is_synthetic=True,
            created_by=u1.id,
        )
        db.add(p)
        db.add(
            Trial(
                nct_id="NCT90000010",
                brief_title="Phase 3 Asthma Saved Search Trial",
                overall_status="RECRUITING",
                phases="PHASE3",
                primary_phase="PHASE3",
                conditions="Asthma",
                primary_condition="Asthma",
                min_age_years=18.0,
                max_age_years=75.0,
                sex="ALL",
                last_update_post_date="2026-12-01",
                ingestion_date="2026-12-01",
                updated_at=old_ts,
            )
        )
        db.add(
            TrialSite(
                nct_id="NCT90000010",
                site_index=1,
                facility="Lucknow Site",
                city="Lucknow",
                country="India",
                site_status="RECRUITING",
                latitude=26.8467,
                longitude=80.9462,
            )
        )
        db.add(
            PipelineRun(
                ingestion_date="2026-12-29",
                status="COMPLETED",
                trigger_mode="incremental",
                since_date="2026-12-22",
                studies_count=1,
                new_studies_count=1,
                updated_studies_count=0,
                unchanged_studies_count=0,
                chunks_reindexed_count=5,
                sites_count=1,
                criteria_count=1,
                dq_passed=True,
            )
        )
        db.commit()
        patient_id = p.id

    app = create_app()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc, TestingSession, patient_id


def _auth_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_saved_search_auth_crud_and_isolation(ss_env) -> None:
    client, SessionLocal, patient_id = ss_env

    # OpenAPI schema exposes /saved-searches
    paths = client.get("/openapi.json").json()["paths"]
    assert "/saved-searches" in paths
    assert "/saved-searches/{search_id}/run" in paths

    # Unauthenticated -> 401
    assert client.get("/saved-searches").status_code == 401
    assert client.post("/saved-searches", json={"name": "Test"}).status_code == 401

    h1 = _auth_headers(client, "coord@test.local", "coord-pass-123")
    h2 = _auth_headers(client, "approver@test.local", "approver-pass-123")

    # Create
    created = client.post(
        "/saved-searches",
        json={
            "name": "Phase 3 Asthma India",
            "patient_id": patient_id,
            "filters": {"condition": "Asthma", "phase": "PHASE3", "country": "India", "q": "  "},
            "notify_on_change": True,
        },
        headers=h1,
    )
    assert created.status_code == 201, created.text
    ss_id = created.json()["id"]
    assert "q" not in created.json()["filters"]

    # Owner list sees 1; other user sees 0
    assert client.get("/saved-searches", headers=h1).json()["meta"]["total"] == 1
    assert client.get("/saved-searches", headers=h2).json()["meta"]["total"] == 0

    # Other user attempting PATCH / DELETE / RUN -> 403
    assert client.patch(f"/saved-searches/{ss_id}", json={"name": "Hijack"}, headers=h2).status_code == 403
    assert client.delete(f"/saved-searches/{ss_id}", headers=h2).status_code == 403
    assert client.post(f"/saved-searches/{ss_id}/run", headers=h2).status_code == 403

    # First run counts existing matching NCTs as new
    run1 = client.post(f"/saved-searches/{ss_id}/run", headers=h1)
    assert run1.status_code == 200
    assert run1.json()["meta"]["total"] == 1
    assert run1.json()["new_match_count"] == 1

    # Immediate re-run with no changes -> 0 new
    run2 = client.post(f"/saved-searches/{ss_id}/run", headers=h1)
    assert run2.status_code == 200
    assert run2.json()["new_match_count"] == 0

    # Simulate incremental refresh updating the matching trial
    with SessionLocal() as db:
        trial = db.get(Trial, "NCT90000010")
        trial.updated_at = datetime.now(timezone.utc) + timedelta(seconds=5)
        trial.last_update_post_date = "2099-01-01"
        db.commit()

    run3 = client.post(f"/saved-searches/{ss_id}/run", headers=h1)
    assert run3.status_code == 200
    assert run3.json()["new_match_count"] == 1

    # Rename via PATCH
    patched = client.patch(
        f"/saved-searches/{ss_id}",
        json={"name": "Asthma Phase 3 Weekly"},
        headers=h1,
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Asthma Phase 3 Weekly"

    # Pipeline status exposes incremental refresh metadata
    pipe = client.get("/pipeline/status", headers=h1)
    assert pipe.status_code == 200
    latest = pipe.json()[0]
    assert latest["trigger_mode"] == "incremental"
    assert latest["since_date"] == "2026-12-22"
    assert latest["new_studies_count"] == 1
    assert latest["chunks_reindexed_count"] == 5

    # Delete
    assert client.delete(f"/saved-searches/{ss_id}", headers=h1).status_code == 204
    assert client.delete(f"/saved-searches/{ss_id}", headers=h1).status_code == 404
