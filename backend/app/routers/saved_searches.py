"""Saved trial searches CRUD and delta re-run endpoints (FR-G01)."""

from __future__ import annotations

import math
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.entities import Patient, SavedSearch, Trial, User
from backend.app.schemas.api import (
    PaginatedMeta,
    SavedSearchCreate,
    SavedSearchListResponse,
    SavedSearchResponse,
    SavedSearchRunResponse,
    SavedSearchUpdate,
)
from backend.app.services.trial_search import search_trials

router = APIRouter(prefix="/saved-searches", tags=["Saved Searches"])


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _clean_saved_filters(raw_filters: dict) -> dict:
    """Preserve non-empty string filters and boolean `expand_mesh` (FR-S01)."""
    clean: dict = {}
    for k, v in raw_filters.items():
        if k == "expand_mesh":
            if isinstance(v, bool) and v:
                clean[k] = True
        elif isinstance(v, str) and v.strip():
            clean[k] = v.strip()
    return clean


def _get_owned_search(db: Session, search_id: int, current_user: User) -> SavedSearch:
    item = db.get(SavedSearch, search_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Saved search not found."
        )
    if item.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this saved search.",
        )
    return item


@router.get("", response_model=SavedSearchListResponse)
def list_saved_searches(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SavedSearchListResponse:
    """List saved searches belonging to the authenticated coordinator."""
    rows = (
        db.execute(
            select(SavedSearch)
            .where(SavedSearch.user_id == current_user.id)
            .order_by(SavedSearch.updated_at.desc(), SavedSearch.id.desc())
        )
        .scalars()
        .all()
    )
    total = len(rows)
    start = (page - 1) * page_size
    return SavedSearchListResponse(
        items=rows[start : start + page_size],
        meta=PaginatedMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, math.ceil(total / page_size)),
        ),
    )


@router.post("", response_model=SavedSearchResponse, status_code=status.HTTP_201_CREATED)
def create_saved_search(
    payload: SavedSearchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SavedSearch:
    """Save a reusable trial filter query (optionally linked to a synthetic patient)."""
    if payload.patient_id is not None and db.get(Patient, payload.patient_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    clean_filters = _clean_saved_filters(payload.filters.model_dump(exclude_none=True))
    saved = SavedSearch(
        user_id=current_user.id,
        patient_id=payload.patient_id,
        name=payload.name.strip(),
        filters=clean_filters,
        notify_on_change=payload.notify_on_change,
    )
    db.add(saved)
    db.commit()
    db.refresh(saved)
    return saved


@router.patch("/{search_id}", response_model=SavedSearchResponse)
def update_saved_search(
    search_id: int,
    payload: SavedSearchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SavedSearch:
    saved = _get_owned_search(db, search_id, current_user)
    updates = payload.model_dump(exclude_unset=True)

    if "patient_id" in updates and updates["patient_id"] is not None:
        if db.get(Patient, updates["patient_id"]) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found."
            )
    if "filters" in updates and updates["filters"] is not None:
        updates["filters"] = _clean_saved_filters(updates["filters"])
    if "name" in updates and isinstance(updates["name"], str):
        updates["name"] = updates["name"].strip()

    for field, value in updates.items():
        setattr(saved, field, value)

    db.commit()
    db.refresh(saved)
    return saved


@router.delete("/{search_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_search(
    search_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    saved = _get_owned_search(db, search_id, current_user)
    db.delete(saved)
    db.commit()


@router.post("/{search_id}/run", response_model=SavedSearchRunResponse)
def run_saved_search(
    search_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SavedSearchRunResponse:
    """Execute a saved search, count matches changed since last run, and update metadata."""
    saved = _get_owned_search(db, search_id, current_user)
    patient: Patient | None = db.get(Patient, saved.patient_id) if saved.patient_id else None
    filters = saved.filters or {}

    started = time.perf_counter()
    # Fetch full matching NCT IDs once for accurate delta counting when previously run
    all_hits, total = search_trials(
        db,
        condition=filters.get("condition"),
        phase=filters.get("phase"),
        country=filters.get("country"),
        distance_band=filters.get("distance_band"),
        patient=patient,
        query=filters.get("q"),
        expand_mesh=bool(filters.get("expand_mesh", False)),
        page=1,
        page_size=max(5000, page * page_size),
    )
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

    prev_run_at = saved.last_run_at
    matching_ncts = {hit["nct_id"] for hit in all_hits}
    new_match_count = 0

    if prev_run_at is None:
        new_match_count = len(matching_ncts)
    elif matching_ncts:
        prev_utc = _as_utc(prev_run_at)
        prev_date_str = prev_utc.strftime("%Y-%m-%d")
        trials = (
            db.execute(select(Trial).where(Trial.nct_id.in_(matching_ncts))).scalars().all()
        )
        for t in trials:
            updated_after_run = t.updated_at is not None and _as_utc(t.updated_at) > prev_utc
            posted_after_run = bool(
                t.last_update_post_date and t.last_update_post_date > prev_date_str
            )
            if updated_after_run or posted_after_run:
                new_match_count += 1

    saved.last_run_at = datetime.now(timezone.utc)
    saved.last_result_count = total
    saved.last_new_match_count = new_match_count
    db.commit()
    db.refresh(saved)

    start = (page - 1) * page_size
    page_items = all_hits[start : start + page_size]
    return SavedSearchRunResponse(
        saved_search=saved,
        items=page_items,
        meta=PaginatedMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, math.ceil(total / page_size)),
        ),
        search_time_ms=elapsed_ms,
        new_match_count=new_match_count,
    )
