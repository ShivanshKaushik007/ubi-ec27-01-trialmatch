"""Gold-layer trial search, Haversine distance banding, and transparent fit scoring.

Responsible-AI / Fairness note (Student_Guidelines.pdf Section 5):
- `fit_score` (0-100) uses ONLY non-demographic clinical/operational factors:
  condition match (50), phase readiness (15), site distance band (20), lab completeness (15).
- Protocol eligibility (`age` / `sex` bounds published on ClinicalTrials.gov) is computed
  separately as `protocol_eligible` + `protocol_notes`, never silently hidden inside ranking.
"""

from __future__ import annotations

import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.entities import Patient, Trial, TrialSite

DISTANCE_BANDS = ["<=50 km", "51-250 km", "251-1000 km", ">1000 km", "Unknown"]

_PHASE_WEIGHT: dict[str, float] = {
    "PHASE3": 15.0,
    "PHASE4": 14.0,
    "PHASE2": 12.0,
    "PHASE1": 9.0,
    "EARLY_PHASE1": 8.0,
    "NA": 7.0,
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two coordinates in kilometers."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


def classify_distance_band(distance_km: float | None) -> str:
    """Map numeric distance in km into a filterable band label."""
    if distance_km is None:
        return "Unknown"
    if distance_km <= 50:
        return "<=50 km"
    if distance_km <= 250:
        return "51-250 km"
    if distance_km <= 1000:
        return "251-1000 km"
    return ">1000 km"


def check_protocol_gates(trial: Trial, patient: Patient) -> tuple[bool, list[str]]:
    """Check published ClinicalTrials.gov age/sex gates separately from fit_score."""
    notes: list[str] = []
    eligible = True

    if trial.min_age_years is not None and patient.age < trial.min_age_years:
        eligible = False
        notes.append(f"Patient age ({patient.age}) below minimum ({trial.min_age_years:g} yrs).")
    if trial.max_age_years is not None and patient.age > trial.max_age_years:
        eligible = False
        notes.append(f"Patient age ({patient.age}) above maximum ({trial.max_age_years:g} yrs).")
    if trial.sex != "ALL" and patient.sex != trial.sex:
        eligible = False
        notes.append(f"Trial restricts sex to {trial.sex}; patient profile is {patient.sex}.")

    if eligible:
        notes.append("Meets structured age and sex protocol gates.")
    return eligible, notes


def compute_fit_score(
    trial: Trial,
    patient: Patient | None,
    distance_km: float | None,
    condition_filter: str | None = None,
) -> tuple[float, dict[str, float]]:
    """Compute a transparent, non-demographic fit score (0-100)."""
    # 1) Condition match (0-50)
    cond_score = 20.0
    trial_cond_text = f"{trial.primary_condition} {trial.conditions}".lower()
    if patient and patient.diagnoses:
        if any(d.lower() in trial_cond_text for d in patient.diagnoses):
            cond_score = 50.0
        elif condition_filter and condition_filter.lower() in trial_cond_text:
            cond_score = 35.0
    elif condition_filter and condition_filter.lower() in trial_cond_text:
        cond_score = 45.0

    # 2) Phase maturity score (0-15)
    phase_score = _PHASE_WEIGHT.get(trial.primary_phase, 8.0)

    # 3) Geographic proximity / distance band (0-20)
    if distance_km is None:
        dist_score = 8.0
    elif distance_km <= 50:
        dist_score = 20.0
    elif distance_km <= 250:
        dist_score = 16.0
    elif distance_km <= 1000:
        dist_score = 11.0
    else:
        dist_score = 5.0

    # 4) Profile lab readiness (0-15) — encourages supplying clinical lab flags
    if patient and patient.lab_flags:
        lab_count = len(patient.lab_flags)
        lab_score = min(15.0, round(lab_count * 3.75, 1))
    else:
        lab_score = 5.0

    total = round(min(100.0, cond_score + phase_score + dist_score + lab_score), 1)
    breakdown = {
        "condition_match": cond_score,
        "phase_readiness": phase_score,
        "site_proximity": dist_score,
        "lab_readiness": lab_score,
    }
    return total, breakdown


def search_trials(
    db: Session,
    *,
    condition: str | None = None,
    phase: str | None = None,
    country: str | None = None,
    distance_band: str | None = None,
    patient: Patient | None = None,
    query: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict[str, Any]], int]:
    """Search recruiting trials + sites, rank by fit_score, and paginate."""
    stmt = (
        select(Trial, TrialSite)
        .join(TrialSite, TrialSite.nct_id == Trial.nct_id)
        .where(Trial.overall_status == "RECRUITING")
    )

    if condition:
        pattern = f"%{condition.strip()}%"
        stmt = stmt.where(
            (Trial.primary_condition.ilike(pattern)) | (Trial.conditions.ilike(pattern))
        )
    if phase:
        stmt = stmt.where(Trial.phases.ilike(f"%{phase.strip()}%"))
    if country:
        stmt = stmt.where(TrialSite.country.ilike(country.strip()))
    if query:
        q = f"%{query.strip()}%"
        stmt = stmt.where(
            (Trial.brief_title.ilike(q)) | (Trial.nct_id.ilike(q)) | (TrialSite.facility.ilike(q))
        )

    rows = db.execute(stmt).all()

    hits: list[dict[str, Any]] = []
    for trial, site in rows:
        distance_km: float | None = None
        if (
            patient is not None
            and patient.latitude is not None
            and patient.longitude is not None
            and site.latitude is not None
            and site.longitude is not None
        ):
            distance_km = haversine_km(
                patient.latitude, patient.longitude, site.latitude, site.longitude
            )
        band = classify_distance_band(distance_km)

        if distance_band and band.lower() != distance_band.strip().lower():
            continue

        fit_score, breakdown = compute_fit_score(
            trial, patient, distance_km, condition_filter=condition
        )
        proto_eligible: bool | None = None
        proto_notes: list[str] = []
        if patient is not None:
            proto_eligible, proto_notes = check_protocol_gates(trial, patient)

        hits.append(
            {
                "nct_id": trial.nct_id,
                "brief_title": trial.brief_title,
                "overall_status": trial.overall_status,
                "phases": trial.phases,
                "primary_phase": trial.primary_phase,
                "conditions": trial.conditions,
                "primary_condition": trial.primary_condition,
                "min_age_years": trial.min_age_years,
                "max_age_years": trial.max_age_years,
                "sex": trial.sex,
                "enrollment_count": trial.enrollment_count,
                "last_update_post_date": trial.last_update_post_date,
                "facility": site.facility,
                "city": site.city,
                "country": site.country,
                "latitude": site.latitude,
                "longitude": site.longitude,
                "distance_km": distance_km,
                "distance_band": band,
                "fit_score": fit_score,
                "score_breakdown": breakdown,
                "protocol_eligible": proto_eligible,
                "protocol_notes": proto_notes,
            }
        )

    # Sort: highest fit score first, then nearest distance, then NCT ID
    hits.sort(
        key=lambda h: (
            -h["fit_score"],
            h["distance_km"] if h["distance_km"] is not None else 1e9,
            h["nct_id"],
        )
    )

    total = len(hits)
    start = (page - 1) * page_size
    end = start + page_size
    return hits[start:end], total
