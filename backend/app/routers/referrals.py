"""Referral queue, human approval gate (FR-M07 / AC-06), and audit trail endpoints."""

from __future__ import annotations

import math
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user, require_role
from backend.app.models.entities import AuditLog, Patient, Referral, Trial, User
from backend.app.schemas.api import (
    AuditLogResponse,
    PaginatedMeta,
    ReferralActionRequest,
    ReferralCreate,
    ReferralListResponse,
    ReferralResponse,
)
from backend.app.services.audit import record_audit_event

router = APIRouter(prefix="/referrals", tags=["Referrals & Approval"])


@router.get("", response_model=ReferralListResponse)
def list_referrals(
    status_filter: str | None = Query(default=None, alias="status"),
    patient_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ReferralListResponse:
    stmt = select(Referral).order_by(Referral.id.desc())
    if status_filter:
        stmt = stmt.where(Referral.status == status_filter.strip().upper())
    if patient_id is not None:
        stmt = stmt.where(Referral.patient_id == patient_id)

    rows = db.execute(stmt).scalars().all()
    total = len(rows)
    start = (page - 1) * page_size
    return ReferralListResponse(
        items=rows[start : start + page_size],
        meta=PaginatedMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, math.ceil(total / page_size)),
        ),
    )


@router.post("", response_model=ReferralResponse, status_code=status.HTTP_201_CREATED)
def create_draft_referral(
    payload: ReferralCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Referral:
    """Create a pending referral draft (never directly 'REFERRED')."""
    if db.get(Patient, payload.patient_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
    if db.get(Trial, payload.nct_id.upper()) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trial not found.")

    referral = Referral(
        patient_id=payload.patient_id,
        nct_id=payload.nct_id.upper(),
        screening_run_id=payload.screening_run_id,
        status="PENDING_APPROVAL",
        rationale=payload.rationale,
        coordinator_notes=payload.coordinator_notes,
        created_by=current_user.id,
    )
    db.add(referral)
    db.flush()
    record_audit_event(
        db,
        entity_type="referral",
        entity_id=referral.id,
        action="CREATED",
        actor=current_user,
        old_status=None,
        new_status="PENDING_APPROVAL",
        notes=payload.coordinator_notes,
    )
    db.commit()
    db.refresh(referral)
    return referral


@router.get("/{referral_id}", response_model=ReferralResponse)
def get_referral(
    referral_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Referral:
    referral = db.get(Referral, referral_id)
    if referral is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referral not found.")
    return referral


@router.patch("/{referral_id}/approve", response_model=ReferralResponse)
def approve_referral(
    referral_id: int,
    payload: ReferralActionRequest | None = None,
    db: Session = Depends(get_db),
    approver: User = Depends(require_role("approver")),
) -> Referral:
    """Approve a pending referral and mark it 'REFERRED' (approver role ONLY, HTTP 403 otherwise)."""
    referral = db.get(Referral, referral_id)
    if referral is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referral not found.")
    if referral.status == "REFERRED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Referral is already approved as REFERRED.",
        )

    old_status = referral.status
    referral.status = "REFERRED"
    referral.approved_by = approver.id
    referral.approved_at = datetime.now(timezone.utc)
    if payload and payload.notes:
        referral.coordinator_notes = payload.notes

    # Atomic audit record committed in the same transaction as the status change
    record_audit_event(
        db,
        entity_type="referral",
        entity_id=referral.id,
        action="APPROVED",
        actor=approver,
        old_status=old_status,
        new_status="REFERRED",
        notes=payload.notes if payload else None,
    )
    db.commit()
    db.refresh(referral)
    return referral


@router.patch("/{referral_id}/reject", response_model=ReferralResponse)
def reject_referral(
    referral_id: int,
    payload: ReferralActionRequest | None = None,
    db: Session = Depends(get_db),
    approver: User = Depends(require_role("approver")),
) -> Referral:
    """Reject a pending referral (approver role ONLY, HTTP 403 otherwise)."""
    referral = db.get(Referral, referral_id)
    if referral is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referral not found.")

    old_status = referral.status
    referral.status = "REJECTED"
    referral.approved_by = approver.id
    referral.approved_at = datetime.now(timezone.utc)
    if payload and payload.notes:
        referral.coordinator_notes = payload.notes

    record_audit_event(
        db,
        entity_type="referral",
        entity_id=referral.id,
        action="REJECTED",
        actor=approver,
        old_status=old_status,
        new_status="REJECTED",
        notes=payload.notes if payload else None,
    )
    db.commit()
    db.refresh(referral)
    return referral


@router.get("/{referral_id}/audit", response_model=list[AuditLogResponse])
def get_referral_audit(
    referral_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[AuditLog]:
    stmt = (
        select(AuditLog)
        .where(AuditLog.entity_type == "referral", AuditLog.entity_id == referral_id)
        .order_by(AuditLog.id.asc())
    )
    return list(db.execute(stmt).scalars().all())
