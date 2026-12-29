"""Pre-Screening Agent endpoints (FR-M06, AC-04, AC-13)."""

from __future__ import annotations

import logging
import time

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.entities import Patient, Referral, ScreeningRun, Trial, User
from backend.app.schemas.api import ScreeningRunRequest, ScreeningRunResponse
from backend.app.services.ai_bridge import run_prescreening_agent
from backend.app.services.audit import record_audit_event
from backend.app.services.pdf_export import build_prescreening_pdf

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/screening", tags=["Pre-Screening Agent"])


@router.post(
    "/{patient_id}/run", response_model=ScreeningRunResponse, status_code=status.HTTP_201_CREATED
)
def run_screening(
    patient_id: int,
    payload: ScreeningRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ScreeningRunResponse:
    """Trigger the Pre-Screening Agent for a patient + trial and save its audit trace.

    Safety guarantee (FR-M07 / AC-06):
    If the agent drafts a referral, it is ALWAYS saved with status 'PENDING_APPROVAL' —
    never 'REFERRED'. Explicit approver confirmation is enforced on PATCH /referrals/{id}/approve.
    """
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    trial = db.get(Trial, payload.nct_id.upper())
    if trial is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trial not found.")

    started = time.perf_counter()
    try:
        agent_result = run_prescreening_agent(db=db, patient=patient, trial=trial)
    except ModuleNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"AI agent dependencies are not yet installed: {exc}",
        ) from exc
    except TimeoutError as exc:
        run = ScreeningRun(
            patient_id=patient.id,
            nct_id=trial.nct_id,
            requested_by=current_user.id,
            recommendation="REVIEW",
            status="TIMEOUT",
            error_message=str(exc),
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="Agent timed out."
        ) from exc

    duration_ms = int((time.perf_counter() - started) * 1000)
    run = ScreeningRun(
        patient_id=patient.id,
        nct_id=trial.nct_id,
        requested_by=current_user.id,
        recommendation=agent_result.get("recommendation", "REVIEW"),
        fit_score=agent_result.get("fit_score"),
        criteria_evaluation=agent_result.get("criteria_evaluation", []),
        tool_trace=agent_result.get("tool_trace", []),
        citations=agent_result.get("citations", []),
        status=agent_result.get("status", "COMPLETED"),
        error_message=agent_result.get("error_message"),
        duration_ms=duration_ms,
    )
    db.add(run)
    db.flush()

    draft_referral_id: int | None = agent_result.get("draft_referral_id")
    # Create pending draft referral if requested and not already created by the agent tool
    if (
        payload.create_draft_referral
        and draft_referral_id is None
        and run.recommendation != "DO_NOT_REFER"
    ):
        draft = Referral(
            patient_id=patient.id,
            nct_id=trial.nct_id,
            screening_run_id=run.id,
            status="PENDING_APPROVAL",
            rationale=agent_result.get("summary_rationale", "Drafted by Pre-Screening Agent."),
            created_by=current_user.id,
        )
        db.add(draft)
        db.flush()
        draft_referral_id = draft.id
        record_audit_event(
            db,
            entity_type="referral",
            entity_id=draft.id,
            action="AGENT_DRAFT_CREATED",
            actor=current_user,
            old_status=None,
            new_status="PENDING_APPROVAL",
            notes=f"Auto-drafted from screening run #{run.id} ({run.recommendation}).",
        )
    elif draft_referral_id is not None:
        # Link existing tool-created draft to this screening_run_id
        existing_ref = db.get(Referral, draft_referral_id)
        if existing_ref is not None:
            existing_ref.screening_run_id = run.id
            existing_ref.status = "PENDING_APPROVAL"  # enforce safety belt

    db.commit()
    db.refresh(run)

    return ScreeningRunResponse(
        id=run.id,
        patient_id=run.patient_id,
        nct_id=run.nct_id,
        requested_by=run.requested_by,
        recommendation=run.recommendation,
        fit_score=run.fit_score,
        criteria_evaluation=run.criteria_evaluation,
        tool_trace=run.tool_trace,
        citations=run.citations,
        status=run.status,
        error_message=run.error_message,
        duration_ms=run.duration_ms,
        draft_referral_id=draft_referral_id,
        created_at=run.created_at,
    )


@router.get("", response_model=list[ScreeningRunResponse])
def list_screening_runs(
    patient_id: int | None = Query(default=None),
    nct_id: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[ScreeningRunResponse]:
    stmt = select(ScreeningRun).order_by(ScreeningRun.id.desc()).limit(limit)
    if patient_id is not None:
        stmt = stmt.where(ScreeningRun.patient_id == patient_id)
    if nct_id:
        stmt = stmt.where(ScreeningRun.nct_id == nct_id.upper())
    runs = db.execute(stmt).scalars().all()
    return [
        ScreeningRunResponse(
            id=r.id,
            patient_id=r.patient_id,
            nct_id=r.nct_id,
            requested_by=r.requested_by,
            recommendation=r.recommendation,
            fit_score=r.fit_score,
            criteria_evaluation=r.criteria_evaluation,
            tool_trace=r.tool_trace,
            citations=r.citations,
            status=r.status,
            error_message=r.error_message,
            duration_ms=r.duration_ms,
            created_at=r.created_at,
        )
        for r in runs
    ]


@router.get("/{run_id}", response_model=ScreeningRunResponse)
def get_screening_run(
    run_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ScreeningRunResponse:
    r = db.get(ScreeningRun, run_id)
    if r is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Screening run not found."
        )
    return ScreeningRunResponse(
        id=r.id,
        patient_id=r.patient_id,
        nct_id=r.nct_id,
        requested_by=r.requested_by,
        recommendation=r.recommendation,
        fit_score=r.fit_score,
        criteria_evaluation=r.criteria_evaluation,
        tool_trace=r.tool_trace,
        citations=r.citations,
        status=r.status,
        error_message=r.error_message,
        duration_ms=r.duration_ms,
        created_at=r.created_at,
    )


@router.get(
    "/{run_id}/export/pdf",
    response_class=Response,
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Downloadable Pre-Screening Summary PDF (FR-G03).",
        }
    },
)
def export_screening_pdf(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Export a print-ready pre-screening summary PDF and record an audit event."""
    run = db.get(ScreeningRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Screening run not found."
        )

    patient = db.get(Patient, run.patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    trial = db.execute(
        select(Trial).options(selectinload(Trial.sites)).where(Trial.nct_id == run.nct_id)
    ).scalar_one_or_none()
    if trial is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trial not found.")

    referral = (
        db.execute(
            select(Referral)
            .where(Referral.screening_run_id == run.id)
            .order_by(Referral.id.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    approver_email: str | None = None
    if referral and referral.approved_by:
        approver_user = db.get(User, referral.approved_by)
        approver_email = approver_user.email if approver_user else None

    pdf_bytes = build_prescreening_pdf(
        run=run,
        patient=patient,
        trial=trial,
        referral=referral,
        requested_by_user=current_user,
        approver_email=approver_email,
    )

    record_audit_event(
        db,
        entity_type="screening_run",
        entity_id=run.id,
        action="EXPORTED_PDF",
        actor=current_user,
        old_status=run.status,
        new_status=run.status,
        notes=f"Exported pre-screening summary PDF for {trial.nct_id}.",
        metadata={"nct_id": trial.nct_id, "patient_id": patient.id},
    )
    db.commit()

    filename = f"trialmatch-screening-{run.id}-{trial.nct_id}.pdf"
    logger.info(
        "screening_pdf_exported",
        extra={
            "extra_fields": {
                "run_id": run.id,
                "nct_id": trial.nct_id,
                "bytes": len(pdf_bytes),
                "actor_user_id": current_user.id,
            }
        },
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
