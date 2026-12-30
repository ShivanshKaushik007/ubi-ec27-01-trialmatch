"""Trial search, ranking, filter options, and detail endpoints (FR-M04, AC-03)."""

from __future__ import annotations

import logging
import math
import time

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import distinct, select
from sqlalchemy.orm import Session, selectinload

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.entities import Patient, Trial, TrialSite, User
from backend.app.schemas.api import (
    MeshCatalogItem,
    PaginatedMeta,
    TrialDetailResponse,
    TrialFilterOptionsResponse,
    TrialMapSitesResponse,
    TrialSearchResponse,
)
from backend.app.services.trial_search import (
    DISTANCE_BANDS,
    build_mesh_expansion,
    get_map_sites,
    parse_bbox,
    search_trials,
)
from pipelines.mesh import list_mesh_categories, search_mesh_catalog

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/trials", tags=["Trials"])


@router.get("/meta/filters", response_model=TrialFilterOptionsResponse)
def get_filter_options(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> TrialFilterOptionsResponse:
    conditions = sorted(
        c for c in db.execute(select(distinct(Trial.primary_condition))).scalars().all() if c
    )
    phases = sorted(
        p for p in db.execute(select(distinct(Trial.primary_phase))).scalars().all() if p
    )
    countries = sorted(
        c for c in db.execute(select(distinct(TrialSite.country))).scalars().all() if c
    )
    return TrialFilterOptionsResponse(
        conditions=conditions,
        phases=phases,
        countries=countries,
        distance_bands=DISTANCE_BANDS,
        mesh_categories=list_mesh_categories(),
    )


@router.get("/meta/mesh", response_model=list[MeshCatalogItem])
def search_mesh_metadata(
    q: str = Query(default="", description="Filter MeSH catalog by ID, label, or synonym"),
    limit: int = Query(default=20, ge=1, le=50),
    _: User = Depends(get_current_user),
) -> list[dict]:
    """Lookup curated MeSH descriptors and ancestor categories (FR-S01)."""
    return search_mesh_catalog(query=q, limit=limit)


@router.get("/search", response_model=TrialSearchResponse)
def search_trials_endpoint(
    response: Response,
    condition: str | None = Query(default=None),
    phase: str | None = Query(default=None),
    country: str | None = Query(default=None),
    distance_band: str | None = Query(default=None),
    patient_id: int | None = Query(
        default=None, description="Rank trials for this synthetic patient"
    ),
    q: str | None = Query(default=None, description="Keyword in title, NCT ID, or facility"),
    expand_mesh: bool = Query(
        default=False,
        description="Expand condition and keyword search via MeSH synonyms and hierarchy (FR-S01)",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> TrialSearchResponse:
    """Filtered, fit-ranked trial search returning response time (AC-03 < 2000 ms)."""
    started = time.perf_counter()

    patient: Patient | None = None
    if patient_id is not None:
        patient = db.get(Patient, patient_id)
        if patient is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    items, total = search_trials(
        db,
        condition=condition,
        phase=phase,
        country=country,
        distance_band=distance_band,
        patient=patient,
        query=q,
        expand_mesh=expand_mesh,
        page=page,
        page_size=page_size,
    )
    mesh_expansion = build_mesh_expansion(condition=condition, query=q) if expand_mesh else None
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    response.headers["X-Search-Time-Ms"] = str(elapsed_ms)
    logger.info(
        "trial_search completed",
        extra={
            "extra_fields": {
                "condition": condition,
                "phase": phase,
                "country": country,
                "distance_band": distance_band,
                "expand_mesh": expand_mesh,
                "total_hits": total,
                "search_time_ms": elapsed_ms,
            }
        },
    )
    return TrialSearchResponse(
        items=items,
        meta=PaginatedMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, math.ceil(total / page_size)),
        ),
        search_time_ms=elapsed_ms,
        mesh_expansion=mesh_expansion,
    )


@router.get("/map-sites", response_model=TrialMapSitesResponse)
def get_trial_map_sites(
    response: Response,
    condition: str | None = Query(default=None),
    phase: str | None = Query(default=None),
    country: str | None = Query(default=None),
    distance_band: str | None = Query(default=None),
    patient_id: int | None = Query(
        default=None, description="Compute distances, fit score, and patient pin location"
    ),
    q: str | None = Query(default=None, description="Keyword in title, NCT ID, or facility"),
    expand_mesh: bool = Query(
        default=False,
        description="Expand condition and keyword search via MeSH synonyms and hierarchy (FR-S01)",
    ),
    bbox: str | None = Query(
        default=None,
        description="Optional viewport bounds: min_lon,min_lat,max_lon,max_lat",
    ),
    zoom: int | None = Query(
        default=None,
        ge=0,
        le=18,
        description="Map zoom level; enables server-side grid clustering below zoom 10 when results exceed limit",
    ),
    cluster: bool = Query(
        default=True,
        description="Allow server-side clustering when zoomed out and matching sites exceed limit",
    ),
    limit: int = Query(default=500, ge=1, le=2000),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> TrialMapSitesResponse:
    """Return compact map-ready recruiting trial sites with coordinate coverage stats (FR-S02).

    Declared before `/{nct_id}` so FastAPI does not treat 'map-sites' as an NCT identifier.
    """
    started = time.perf_counter()

    try:
        parsed_bbox = parse_bbox(bbox)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    patient: Patient | None = None
    if patient_id is not None:
        patient = db.get(Patient, patient_id)
        if patient is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    result = get_map_sites(
        db,
        condition=condition,
        phase=phase,
        country=country,
        distance_band=distance_band,
        patient=patient,
        query=q,
        expand_mesh=expand_mesh,
        bbox=parsed_bbox,
        zoom=zoom,
        cluster=cluster,
        limit=limit,
    )
    mesh_expansion = build_mesh_expansion(condition=condition, query=q) if expand_mesh else None
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    response.headers["X-Search-Time-Ms"] = str(elapsed_ms)
    return TrialMapSitesResponse(
        mode=result["mode"],
        zoom=result["zoom"],
        cell_deg=result["cell_deg"],
        items=result["items"],
        clusters=result["clusters"],
        total_matching_sites=result["total_matching_sites"],
        mappable_sites=result["mappable_sites"],
        missing_coords_count=result["missing_coords_count"],
        truncated=result["truncated"],
        limit=result["limit"],
        query_time_ms=elapsed_ms,
        mesh_expansion=mesh_expansion,
        patient_location=result["patient_location"],
    )


@router.get("/{nct_id}", response_model=TrialDetailResponse)
def get_trial_detail(
    nct_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Trial:
    stmt = (
        select(Trial)
        .options(selectinload(Trial.sites), selectinload(Trial.criteria))
        .where(Trial.nct_id == nct_id.upper())
    )
    trial = db.execute(stmt).scalar_one_or_none()
    if trial is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trial not found.")
    return trial
