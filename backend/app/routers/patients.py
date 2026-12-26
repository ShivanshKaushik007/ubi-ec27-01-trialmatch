"""Synthetic patient profile CRUD endpoints (FR-M03)."""

from __future__ import annotations

import math
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.entities import Patient, User
from backend.app.schemas.api import (
    PaginatedMeta,
    PatientCreate,
    PatientListResponse,
    PatientResponse,
    PatientUpdate,
)

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.get("", response_model=PatientListResponse)
def list_patients(
    search: str | None = Query(default=None, description="Search by name, code, or country"),
    diagnosis: str | None = Query(default=None, description="Filter by diagnosis keyword"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> PatientListResponse:
    stmt = select(Patient)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            (Patient.display_name.ilike(pattern))
            | (Patient.external_code.ilike(pattern))
            | (Patient.country.ilike(pattern))
        )

    rows = db.execute(stmt.order_by(Patient.id.desc())).scalars().all()
    if diagnosis:
        d_low = diagnosis.strip().lower()
        rows = [p for p in rows if any(d_low in str(d).lower() for d in (p.diagnoses or []))]

    total = len(rows)
    start = (page - 1) * page_size
    page_items = rows[start : start + page_size]
    return PatientListResponse(
        items=page_items,
        meta=PaginatedMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, math.ceil(total / page_size)),
        ),
    )


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient(
    payload: PatientCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Patient:
    """Create a de-identified synthetic patient profile."""
    ext_code = payload.external_code or f"SYN-PT-{uuid.uuid4().hex[:8].upper()}"
    existing = db.execute(
        select(Patient).where(Patient.external_code == ext_code)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Patient with external_code '{ext_code}' already exists.",
        )

    patient = Patient(
        external_code=ext_code,
        display_name=payload.display_name,
        age=payload.age,
        sex=payload.sex,
        diagnoses=payload.diagnoses,
        current_medications=payload.current_medications,
        city=payload.city,
        country=payload.country,
        latitude=payload.latitude,
        longitude=payload.longitude,
        lab_flags=payload.lab_flags,
        is_synthetic=True,
        created_by=current_user.id,
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient


@router.get("/{patient_id}", response_model=PatientResponse)
def get_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
    return patient


@router.patch("/{patient_id}", response_model=PatientResponse)
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(patient, field, value)

    db.commit()
    db.refresh(patient)
    return patient


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> None:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
    db.delete(patient)
    db.commit()


@router.get("/stats/count")
def count_patients(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, int]:
    total = db.execute(select(func.count(Patient.id))).scalar_one()
    return {"total_patients": int(total)}
