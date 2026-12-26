"""Pipeline status, data quality results, and dashboard KPI summary endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.entities import (
    ConditionRecruitmentSummary,
    Patient,
    PipelineRun,
    Referral,
    ScreeningRun,
    Trial,
    TrialSite,
    User,
)
from backend.app.schemas.api import DashboardSummaryResponse, PipelineRunResponse

router = APIRouter(tags=["Pipeline & Dashboard"])


@router.get("/pipeline/status", response_model=list[PipelineRunResponse])
def get_pipeline_status(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[PipelineRun]:
    """Return recent pipeline runs along with all persisted data quality check results."""
    stmt = (
        select(PipelineRun)
        .options(selectinload(PipelineRun.dq_checks))
        .order_by(PipelineRun.id.desc())
        .limit(limit)
    )
    return list(db.execute(stmt).scalars().all())


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> DashboardSummaryResponse:
    """Return high-level KPI totals and Gold condition_recruitment_summary for charts."""
    total_trials = db.execute(select(func.count(Trial.nct_id))).scalar_one()
    recruiting_trials = db.execute(
        select(func.count(Trial.nct_id)).where(Trial.overall_status == "RECRUITING")
    ).scalar_one()
    total_sites = db.execute(select(func.count(TrialSite.id))).scalar_one()
    total_patients = db.execute(select(func.count(Patient.id))).scalar_one()
    total_referrals = db.execute(select(func.count(Referral.id))).scalar_one()
    pending_referrals = db.execute(
        select(func.count(Referral.id)).where(Referral.status == "PENDING_APPROVAL")
    ).scalar_one()
    approved_referrals = db.execute(
        select(func.count(Referral.id)).where(Referral.status == "REFERRED")
    ).scalar_one()
    total_runs = db.execute(select(func.count(ScreeningRun.id))).scalar_one()

    latest_pipe = db.execute(
        select(PipelineRun).order_by(PipelineRun.id.desc()).limit(1)
    ).scalar_one_or_none()
    breakdown = db.execute(select(ConditionRecruitmentSummary)).scalars().all()

    return DashboardSummaryResponse(
        total_trials=int(total_trials),
        recruiting_trials=int(recruiting_trials),
        total_sites=int(total_sites),
        total_patients=int(total_patients),
        total_referrals=int(total_referrals),
        pending_referrals=int(pending_referrals),
        approved_referrals=int(approved_referrals),
        total_screening_runs=int(total_runs),
        latest_dq_passed=latest_pipe.dq_passed if latest_pipe else None,
        condition_breakdown=[
            {
                "primary_condition": b.primary_condition,
                "primary_phase": b.primary_phase,
                "country": b.country,
                "trial_count": b.trial_count,
                "site_count": b.site_count,
                "total_enrollment": b.total_enrollment,
            }
            for b in breakdown
        ],
    )
