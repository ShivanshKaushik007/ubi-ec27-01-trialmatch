"""Unit and API integration tests for Pre-Screening Summary PDF export (FR-G03)."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.security import hash_password
from backend.app.main import create_app
from backend.app.models.entities import (
    AuditLog,
    Patient,
    Referral,
    ScreeningRun,
    Trial,
    TrialSite,
    User,
)
from backend.app.services.pdf_export import build_prescreening_pdf


def _count_pdf_pages(pdf_bytes: bytes) -> int:
    # Matches page objects (/Type /Page) without counting /Type /Pages
    return len(re.findall(rb"/Type\s*/Page(?!s)\b", pdf_bytes))


def test_pdf_builder_multipage_and_xml_escaping() -> None:
    now = datetime(2026, 12, 29, 14, 0, tzinfo=timezone.utc)
    patient = SimpleNamespace(
        id=7,
        external_code="SYN-PT-0007",
        display_name="Synthetic <Test> & Co.",
        age=54,
        sex="FEMALE",
        city="Lucknow",
        country="India",
        diagnoses=["Type 2 Diabetes", "Hypertension"],
        current_medications=["Metformin 500mg", "Lisinopril"],
        lab_flags={"egfr_ml_min": 68, "smoker_status": "never"},
    )
    site = SimpleNamespace(facility="Lucknow Medical Center", city="Lucknow", country="India")
    trial = SimpleNamespace(
        nct_id="NCT90000042",
        brief_title="Phase 3 Diabetes & BP Study (HbA1c < 10% & >= 7%)",
        primary_condition="Type 2 Diabetes",
        primary_phase="PHASE3",
        phases="PHASE3",
        overall_status="RECRUITING",
        min_age_years=18.0,
        max_age_years=75.0,
        sex="ALL",
        enrollment_count=400,
        last_update_post_date="2026-12-20",
        sites=[site],
    )
    criteria = []
    for idx in range(1, 31):
        is_missing = idx in (3, 9)
        criteria.append(
            {
                "criterion_index": idx,
                "criterion_type": "inclusion" if idx <= 20 else "exclusion",
                "criterion_text": (
                    f"Criterion #{idx}: HbA1c ≥ 7.0% & ≤ 10.5%, "
                    "eosinophils > 300 cells/µL -> verify 'documented' \"baseline\" lab."
                ),
                "status": "unknown" if is_missing else ("met" if idx % 3 else "not_met"),
                "evaluation_method": "rule" if idx % 2 else "rule+llm",
                "rationale": (
                    "Missing required lab value 'HbA1c (%)' in patient profile."
                    if is_missing
                    else "Evaluated against structured bounds (min=7.0, max=10.5) & notes."
                ),
                "missing_lab": "HbA1c (%)" if is_missing else None,
                "missing_lab_key": "hba1c_pct" if is_missing else None,
                "citation": f"NCT90000042 | inclusion #{idx}",
            }
        )
    run = SimpleNamespace(
        id=42,
        patient_id=7,
        nct_id="NCT90000042",
        recommendation="REVIEW",
        fit_score=84.5,
        status="COMPLETED",
        duration_ms=412,
        created_at=now,
        criteria_evaluation=criteria,
        tool_trace=[
            {
                "step": 1,
                "tool_name": "search_trials",
                "duration_ms": 12.4,
                "output_summary": "Found 10 matches; fit_score=84.5.",
                "error": None,
            },
            {
                "step": 2,
                "tool_name": "retrieve_criteria",
                "duration_ms": 22.1,
                "output_summary": "Retrieved 30 criterion bullets.",
                "error": None,
            },
        ],
    )
    referral = SimpleNamespace(
        id=19,
        status="REFERRED",
        approved_at=now,
        coordinator_notes="Reviewed HbA1c < 10.5% & approved for outreach.",
    )
    user = SimpleNamespace(email="coord@test.local")

    pdf_bytes = build_prescreening_pdf(
        run=run,
        patient=patient,
        trial=trial,
        referral=referral,
        requested_by_user=user,
        approver_email="approver@test.local",
    )
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes[-64:]
    assert _count_pdf_pages(pdf_bytes) >= 2
    assert len(pdf_bytes) > 2500


def test_pdf_builder_handles_empty_criteria_and_no_referral() -> None:
    now = datetime(2026, 12, 29, 14, 0, tzinfo=timezone.utc)
    patient = SimpleNamespace(
        id=1,
        external_code="SYN-PT-0001",
        display_name="Empty Labs Patient",
        age=30,
        sex="MALE",
        city=None,
        country="India",
        diagnoses=[],
        current_medications=[],
        lab_flags={},
    )
    trial = SimpleNamespace(
        nct_id="NCT90000001",
        brief_title="Minimal Trial",
        primary_condition="Asthma",
        primary_phase="NA",
        phases="NA",
        overall_status="RECRUITING",
        min_age_years=None,
        max_age_years=None,
        sex="ALL",
        enrollment_count=None,
        last_update_post_date=None,
        sites=[],
    )
    run = SimpleNamespace(
        id=1,
        patient_id=1,
        nct_id="NCT90000001",
        recommendation="REVIEW",
        fit_score=None,
        status="COMPLETED",
        duration_ms=0,
        created_at=now,
        criteria_evaluation=[],
        tool_trace=[],
    )

    pdf_bytes = build_prescreening_pdf(run=run, patient=patient, trial=trial, referral=None)
    assert pdf_bytes.startswith(b"%PDF-")
    assert _count_pdf_pages(pdf_bytes) == 1


@pytest.fixture()
def pdf_env():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        coord = User(
            email="coord@test.local",
            full_name="Test Coordinator",
            hashed_password=hash_password("coord-pass-123"),
            role="standard",
        )
        db.add(coord)
        db.add(
            Trial(
                nct_id="NCT90000001",
                brief_title="Phase 3 Asthma Study",
                overall_status="RECRUITING",
                phases="PHASE3",
                primary_phase="PHASE3",
                conditions="Asthma",
                primary_condition="Asthma",
                min_age_years=18.0,
                max_age_years=75.0,
                sex="ALL",
                ingestion_date="2026-12-29",
            )
        )
        db.add(
            TrialSite(
                nct_id="NCT90000001",
                site_index=1,
                facility="Lucknow Site",
                city="Lucknow",
                country="India",
                site_status="RECRUITING",
            )
        )
        patient = Patient(
            external_code="SYN-PT-0101",
            display_name="PDF Export Patient",
            age=41,
            sex="FEMALE",
            diagnoses=["Asthma"],
            current_medications=["Albuterol"],
            city="Lucknow",
            country="India",
            lab_flags={"fev1_pct_predicted": 70},
            is_synthetic=True,
        )
        db.add(patient)
        db.flush()

        run = ScreeningRun(
            patient_id=patient.id,
            nct_id="NCT90000001",
            requested_by=coord.id,
            recommendation="REVIEW",
            fit_score=88.0,
            criteria_evaluation=[
                {
                    "criterion_index": 1,
                    "criterion_type": "inclusion",
                    "criterion_text": "Blood eosinophils >= 300 cells/uL.",
                    "status": "unknown",
                    "evaluation_method": "rule",
                    "rationale": "Missing required lab value 'Blood eosinophils (cells/uL)'.",
                    "missing_lab": "Blood eosinophils (cells/uL)",
                    "missing_lab_key": "eosinophils_cells_ul",
                    "citation": "NCT90000001 | inclusion #1",
                }
            ],
            tool_trace=[
                {
                    "step": 1,
                    "tool_name": "compare_profile",
                    "duration_ms": 4.2,
                    "output_summary": "0 met, 0 not met, 1 unknown.",
                    "error": None,
                }
            ],
            citations=[{"nct_id": "NCT90000001", "citation": "NCT90000001 | inclusion #1"}],
            status="COMPLETED",
            duration_ms=125,
        )
        db.add(run)
        db.flush()

        ref = Referral(
            patient_id=patient.id,
            nct_id="NCT90000001",
            screening_run_id=run.id,
            status="PENDING_APPROVAL",
            rationale="Pending lab verification.",
            created_by=coord.id,
        )
        db.add(ref)
        db.commit()
        run_id, ref_id = run.id, ref.id

    app = create_app()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc, TestingSession, run_id, ref_id


def test_export_pdf_endpoint_auth_headers_and_audit(pdf_env) -> None:
    client, SessionLocal, run_id, ref_id = pdf_env

    # OpenAPI schema includes new endpoint
    spec = client.get("/openapi.json")
    assert spec.status_code == 200
    assert "/screening/{run_id}/export/pdf" in spec.json()["paths"]

    # Unauthenticated -> 401
    assert client.get(f"/screening/{run_id}/export/pdf").status_code == 401

    login = client.post(
        "/auth/login", data={"username": "coord@test.local", "password": "coord-pass-123"}
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Missing run -> 404
    assert client.get("/screening/99999/export/pdf", headers=headers).status_code == 404

    # Valid export -> 200 PDF + headers
    resp = client.get(f"/screening/{run_id}/export/pdf", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert f"trialmatch-screening-{run_id}-NCT90000001.pdf" in resp.headers["content-disposition"]
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.content.startswith(b"%PDF-")

    # Audit log recorded for screening_run without polluting referral audit trail
    with SessionLocal() as db:
        entries = (
            db.execute(
                select(AuditLog).where(
                    AuditLog.entity_type == "screening_run", AuditLog.entity_id == run_id
                )
            )
            .scalars()
            .all()
        )
        assert len(entries) == 1
        assert entries[0].action == "EXPORTED_PDF"
        assert entries[0].actor_email == "coord@test.local"

    ref_audit = client.get(f"/referrals/{ref_id}/audit", headers=headers)
    assert ref_audit.status_code == 200
    assert ref_audit.json() == []
