"""Integration tests for TrialMatch FastAPI endpoints (auth, RBAC 401/403, CRUD, audit log).

Uses an isolated temporary SQLite database via FastAPI dependency override so CI
and local pytest run fast without requiring a running PostgreSQL container.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.security import hash_password
from backend.app.main import create_app
from backend.app.models.entities import (
    ConditionRecruitmentSummary,
    DQCheckResult,
    EligibilityCriterion,
    PipelineRun,
    Trial,
    TrialSite,
    User,
)


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        db.add_all(
            [
                User(
                    email="coord@test.local",
                    full_name="Test Coordinator",
                    hashed_password=hash_password("coord-pass-123"),
                    role="standard",
                ),
                User(
                    email="approver@test.local",
                    full_name="Test Approver",
                    hashed_password=hash_password("approver-pass-123"),
                    role="approver",
                ),
            ]
        )
        db.add(
            Trial(
                nct_id="NCT90000001",
                brief_title="Phase 3 Asthma Biologic Trial",
                overall_status="RECRUITING",
                phases="PHASE3",
                primary_phase="PHASE3",
                conditions="Asthma",
                primary_condition="Asthma",
                eligibility_criteria="Inclusion Criteria:\n* Age 18-75.\nExclusion Criteria:\n* Smoker.",
                min_age_years=18.0,
                max_age_years=75.0,
                sex="ALL",
                enrollment_count=200,
                ingestion_date="2026-12-25",
            )
        )
        db.add(
            TrialSite(
                nct_id="NCT90000001",
                site_index=1,
                facility="Lucknow Chest Institute",
                city="Lucknow",
                country="India",
                site_status="RECRUITING",
                latitude=26.8467,
                longitude=80.9462,
            )
        )
        db.add(
            EligibilityCriterion(
                nct_id="NCT90000001",
                criterion_type="inclusion",
                criterion_index=1,
                criterion_text="Age 18-75 years with Asthma diagnosis.",
            )
        )
        run = PipelineRun(
            ingestion_date="2026-12-25",
            status="COMPLETED",
            studies_count=1,
            sites_count=1,
            criteria_count=1,
            dq_passed=True,
            notes="test run",
        )
        db.add(run)
        db.flush()
        db.add(
            DQCheckResult(
                pipeline_run_id=run.id,
                check_name="nct_id_unique_and_format",
                passed=True,
                failed_count=0,
                total_count=1,
                severity="error",
                details="Duplicates=0",
            )
        )
        db.add(
            ConditionRecruitmentSummary(
                primary_condition="Asthma",
                primary_phase="PHASE3",
                country="India",
                trial_count=1,
                site_count=1,
                total_enrollment=200,
            )
        )
        db.commit()

    app = create_app()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_health_and_openapi_docs(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["database"] == "ok"

    spec = client.get("/openapi.json")
    assert spec.status_code == 200
    paths = spec.json()["paths"]
    for expected in [
        "/patients",
        "/trials/search",
        "/screening/{patient_id}/run",
        "/chat",
        "/referrals/{referral_id}/approve",
    ]:
        assert expected in paths, f"Missing endpoint in OpenAPI schema: {expected}"


def test_unauthenticated_returns_401(client: TestClient) -> None:
    assert client.get("/patients").status_code == 401
    assert client.get("/trials/search").status_code == 401
    assert client.patch("/referrals/1/approve").status_code == 401
    assert client.get("/auth/me").status_code == 401


def test_bad_login_returns_consistent_401_error(client: TestClient) -> None:
    resp = client.post("/auth/login", data={"username": "coord@test.local", "password": "wrong"})
    assert resp.status_code == 401
    body = resp.json()
    assert body["error_code"] == "HTTP_401"
    assert "request_id" in body


def test_patient_crud_and_synthetic_guardrail(client: TestClient) -> None:
    token = _login(client, "coord@test.local", "coord-pass-123")
    headers = {"Authorization": f"Bearer {token}"}

    # Reject non-synthetic patient flag (422)
    bad = client.post(
        "/patients",
        json={
            "display_name": "Real?",
            "age": 40,
            "sex": "MALE",
            "country": "India",
            "is_synthetic": False,
        },
        headers=headers,
    )
    assert bad.status_code == 422

    # Create
    created = client.post(
        "/patients",
        json={
            "display_name": "Synthetic Demo Patient",
            "age": 45,
            "sex": "FEMALE",
            "diagnoses": ["Asthma"],
            "current_medications": ["Albuterol"],
            "city": "Lucknow",
            "country": "India",
            "latitude": 26.8467,
            "longitude": 80.9462,
            "lab_flags": {"fev1_pct_predicted": 68, "eosinophils_cells_ul": 350},
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    pid = created.json()["id"]

    # Read / List
    listing = client.get("/patients", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["meta"]["total"] == 1

    # Update
    updated = client.patch(f"/patients/{pid}", json={"age": 46}, headers=headers)
    assert updated.status_code == 200
    assert updated.json()["age"] == 46

    # Ranked Trial Search with 3 filters (AC-03 < 2000ms)
    search = client.get(
        "/trials/search",
        params={"condition": "Asthma", "phase": "PHASE3", "country": "India", "patient_id": pid},
        headers=headers,
    )
    assert search.status_code == 200
    data = search.json()
    assert data["meta"]["total"] == 1
    assert data["items"][0]["nct_id"] == "NCT90000001"
    assert data["items"][0]["fit_score"] > 80
    assert data["search_time_ms"] < 2000

    # Delete
    deleted = client.delete(f"/patients/{pid}", headers=headers)
    assert deleted.status_code == 204
    assert client.get(f"/patients/{pid}", headers=headers).status_code == 404


def test_referral_approval_rbac_and_audit_log(client: TestClient) -> None:
    coord_headers = {
        "Authorization": f"Bearer {_login(client, 'coord@test.local', 'coord-pass-123')}"
    }
    appr_headers = {
        "Authorization": f"Bearer {_login(client, 'approver@test.local', 'approver-pass-123')}"
    }

    pt = client.post(
        "/patients",
        json={
            "display_name": "PT Audit",
            "age": 35,
            "sex": "MALE",
            "diagnoses": ["Asthma"],
            "country": "India",
        },
        headers=coord_headers,
    ).json()

    # Standard user creates pending referral draft
    ref_resp = client.post(
        "/referrals",
        json={"patient_id": pt["id"], "nct_id": "NCT90000001", "rationale": "Strong asthma match."},
        headers=coord_headers,
    )
    assert ref_resp.status_code == 201
    ref_id = ref_resp.json()["id"]
    assert ref_resp.json()["status"] == "PENDING_APPROVAL"

    # Standard user attempting to approve OR reject MUST get 403 (AC-06 / AC-11)
    assert client.patch(f"/referrals/{ref_id}/approve", headers=coord_headers).status_code == 403
    assert client.patch(f"/referrals/{ref_id}/reject", headers=coord_headers).status_code == 403

    # Approver approves -> REFERRED + audit log entry written atomically
    approved = client.patch(
        f"/referrals/{ref_id}/approve",
        json={"notes": "Verified labs and inclusion criteria."},
        headers=appr_headers,
    )
    assert approved.status_code == 200
    body = approved.json()
    assert body["status"] == "REFERRED"
    assert body["approved_by"] is not None
    assert body["approved_at"] is not None

    audit = client.get(f"/referrals/{ref_id}/audit", headers=coord_headers)
    assert audit.status_code == 200
    actions = [entry["action"] for entry in audit.json()]
    assert actions == ["CREATED", "APPROVED"]


def test_dashboard_and_pipeline_status(client: TestClient) -> None:
    headers = {"Authorization": f"Bearer {_login(client, 'coord@test.local', 'coord-pass-123')}"}
    pipe = client.get("/pipeline/status", headers=headers)
    assert pipe.status_code == 200
    assert pipe.json()[0]["dq_checks"][0]["check_name"] == "nct_id_unique_and_format"

    dash = client.get("/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["recruiting_trials"] == 1
    assert dash.json()["latest_dq_passed"] is True
