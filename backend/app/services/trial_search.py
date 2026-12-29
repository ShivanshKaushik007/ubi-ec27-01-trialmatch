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

from sqlalchemy import Text, select, type_coerce
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Session, load_only

from backend.app.models.entities import Patient, Trial, TrialSite
from pipelines.mesh import expand_mesh_query, map_study_conditions_to_mesh

DISTANCE_BANDS = ["<=50 km", "51-250 km", "251-1000 km", ">1000 km", "Unknown"]

_PHASE_WEIGHT: dict[str, float] = {
    "PHASE3": 15.0,
    "PHASE4": 14.0,
    "PHASE2": 12.0,
    "PHASE1": 9.0,
    "EARLY_PHASE1": 8.0,
    "NA": 7.0,
}


def _trial_mesh_profile(
    trial: Any,
) -> tuple[list[dict[str, str]], set[str], set[str], dict[str, str]]:
    """Extract normalized MeSH descriptors, ancestor IDs, and display labels for a trial.

    Falls back to on-the-fly taxonomy mapping when stored JSONB columns are empty
    (e.g. un-backfilled rows or minimal unit-test fixtures).
    """
    raw_terms = list(getattr(trial, "mesh_terms", None) or [])
    raw_anc = list(getattr(trial, "mesh_ancestors", None) or [])
    raw_ids = list(getattr(trial, "mesh_ids", None) or [])

    if not raw_terms and not raw_ids:
        cond_text = str(getattr(trial, "conditions", "") or "")
        primary = str(getattr(trial, "primary_condition", "") or "")
        cond_list = [c.strip() for c in cond_text.split("|") if c.strip()]
        mapped = map_study_conditions_to_mesh({}, cond_list, primary)
        raw_terms = mapped["mesh_terms"]
        raw_anc = mapped["mesh_ancestors"]
        raw_ids = mapped["mesh_ids"]

    descriptor_ids: set[str] = set()
    ancestor_ids: set[str] = set()
    labels_by_id: dict[str, str] = {}

    for t in raw_terms:
        if isinstance(t, dict) and t.get("id"):
            tid = str(t["id"]).upper()
            descriptor_ids.add(tid)
            if t.get("term"):
                labels_by_id[tid] = str(t["term"])
    for a in raw_anc:
        if isinstance(a, dict) and a.get("id"):
            aid = str(a["id"]).upper()
            if aid not in descriptor_ids:
                ancestor_ids.add(aid)
            if a.get("term"):
                labels_by_id.setdefault(aid, str(a["term"]))
    for mid in raw_ids:
        if mid:
            mid_u = str(mid).upper()
            if mid_u not in descriptor_ids and mid_u not in ancestor_ids:
                ancestor_ids.add(mid_u)

    return raw_terms, descriptor_ids, ancestor_ids, labels_by_id


def build_mesh_expansion(
    condition: str | None = None,
    query: str | None = None,
) -> dict[str, Any] | None:
    """Resolve condition filter (preferred) or free-text query into UI expansion metadata."""
    target = (condition or "").strip() or (query or "").strip()
    if not target:
        return None
    exp = expand_mesh_query(target)
    if not exp["all_mesh_ids"]:
        return None
    return {
        "query": exp["query"],
        "descriptor_ids": exp["descriptor_ids"],
        "hierarchy_ids": exp["hierarchy_ids"],
        "matched_terms": exp["matched_terms"],
    }


def evaluate_condition_match(
    trial: Any,
    patient: Patient | None,
    condition_filter: str | None = None,
    *,
    expand_mesh: bool = False,
    cond_expansion: dict[str, Any] | None = None,
    diag_expansions: list[dict[str, Any]] | None = None,
) -> tuple[float, str, list[str]]:
    """Score condition fit (0-50) and classify exact vs MeSH synonym vs hierarchy match."""
    trial_cond_text = f"{trial.primary_condition} {trial.conditions}".lower()
    cond_clean = (condition_filter or "").strip().lower()
    has_diagnoses = bool(patient and patient.diagnoses)

    # 1) Exact substring match against patient diagnosis (highest precision)
    if has_diagnoses and any(d.lower() in trial_cond_text for d in patient.diagnoses):
        return 50.0, "exact", []

    # 2) MeSH expansion checks (only when enabled)
    if expand_mesh:
        _, desc_ids, anc_ids, labels_by_id = _trial_mesh_profile(trial)
        all_trial_ids = desc_ids | anc_ids

        if has_diagnoses:
            d_exps = (
                diag_expansions
                if diag_expansions is not None
                else [expand_mesh_query(d) for d in patient.diagnoses]
            )
            syn_hits: set[str] = set()
            hier_hits: set[str] = set()
            for exp in d_exps:
                syn_hits.update(desc_ids & set(exp["descriptor_ids"]))
                hier_hits.update(all_trial_ids & set(exp["hierarchy_ids"]))
            if syn_hits:
                labels = sorted(f"{labels_by_id.get(i, i)} [{i}]" for i in syn_hits)
                return 46.0, "mesh_synonym", labels
            if hier_hits:
                labels = sorted(f"{labels_by_id.get(i, i)} [{i}]" for i in hier_hits)
                return 40.0, "mesh_hierarchy", labels

        if cond_clean and cond_clean in trial_cond_text:
            return (35.0 if has_diagnoses else 45.0), "filter", []

        if cond_clean:
            c_exp = (
                cond_expansion
                if cond_expansion is not None
                else expand_mesh_query(condition_filter)
            )
            syn_hits = desc_ids & set(c_exp["descriptor_ids"])
            hier_hits = all_trial_ids & set(c_exp["hierarchy_ids"])
            if syn_hits:
                labels = sorted(f"{labels_by_id.get(i, i)} [{i}]" for i in syn_hits)
                return (32.0 if has_diagnoses else 42.0), "mesh_synonym", labels
            if hier_hits:
                labels = sorted(f"{labels_by_id.get(i, i)} [{i}]" for i in hier_hits)
                return (28.0 if has_diagnoses else 38.0), "mesh_hierarchy", labels

        return 20.0, "none", []

    # 3) Legacy non-MeSH substring matching
    if cond_clean and cond_clean in trial_cond_text:
        return (35.0 if has_diagnoses else 45.0), "filter", []
    return 20.0, "none", []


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
    *,
    expand_mesh: bool = False,
    condition_match: tuple[float, str, list[str]] | None = None,
) -> tuple[float, dict[str, float]]:
    """Compute a transparent, non-demographic fit score (0-100)."""
    # 1) Condition match (0-50)
    if condition_match is not None:
        cond_score = condition_match[0]
    else:
        cond_score, _, _ = evaluate_condition_match(
            trial, patient, condition_filter=condition_filter, expand_mesh=expand_mesh
        )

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


def _build_base_trial_site_stmt(
    db: Session,
    *,
    condition: str | None = None,
    phase: str | None = None,
    country: str | None = None,
    patient: Patient | None = None,
    query: str | None = None,
    expand_mesh: bool = False,
):
    """Build shared SQLAlchemy SELECT/WHERE state for recruiting trial-site queries."""
    dialect = db.bind.dialect.name if db.bind is not None else ""
    cond_expansion = expand_mesh_query(condition) if (expand_mesh and condition) else None
    q_expansion = expand_mesh_query(query) if (expand_mesh and query) else None
    diag_expansions = (
        [expand_mesh_query(d) for d in patient.diagnoses]
        if (expand_mesh and patient and patient.diagnoses)
        else None
    )

    preds = [Trial.overall_status == "RECRUITING"]

    if condition:
        pattern = f"%{condition.strip()}%"
        literal_cond = (Trial.primary_condition.ilike(pattern)) | (Trial.conditions.ilike(pattern))
        if expand_mesh and cond_expansion and cond_expansion["all_mesh_ids"]:
            if dialect == "postgresql":
                # Keep raw `trials.mesh_ids` (no CAST) so PostgreSQL uses ix_trials_mesh_ids_gin,
                # and bind `text[]` to match the native `jsonb ?| text[]` operator strictly.
                mesh_pred = type_coerce(Trial.mesh_ids, JSONB).has_any(
                    type_coerce(cond_expansion["all_mesh_ids"], ARRAY(Text))
                )
                preds.append(literal_cond | mesh_pred)
            # On SQLite, apply exact OR MeSH filter in Python below so JSON lists work identically
        else:
            preds.append(literal_cond)
    if phase:
        preds.append(Trial.phases.ilike(f"%{phase.strip()}%"))
    if country:
        preds.append(TrialSite.country.ilike(country.strip()))
    if query:
        q_pat = f"%{query.strip()}%"
        literal_q = (
            (Trial.brief_title.ilike(q_pat))
            | (Trial.nct_id.ilike(q_pat))
            | (TrialSite.facility.ilike(q_pat))
        )
        if expand_mesh and q_expansion and q_expansion["all_mesh_ids"]:
            if dialect == "postgresql":
                mesh_q_pred = type_coerce(Trial.mesh_ids, JSONB).has_any(
                    type_coerce(q_expansion["all_mesh_ids"], ARRAY(Text))
                )
                preds.append(literal_q | mesh_q_pred)
            # On SQLite, filter in Python below
        else:
            preds.append(literal_q)

    return dialect, preds, cond_expansion, q_expansion, diag_expansions


def _query_and_score_hits(
    db: Session,
    *,
    condition: str | None = None,
    phase: str | None = None,
    country: str | None = None,
    distance_band: str | None = None,
    patient: Patient | None = None,
    query: str | None = None,
    expand_mesh: bool = False,
    bbox: tuple[float, float, float, float] | None = None,
    include_mesh_terms: bool = True,
) -> list[dict[str, Any]]:
    """Query recruiting trial-site rows, apply MeSH/distance/bbox filters, score, and rank.

    Uses `load_only` to skip heavy text columns (`eligibility_criteria`, `brief_summary`,
    `arms_interventions_text`, `official_title`) and caches per-trial MeSH/gate evaluations
    because ~22k site rows come from only ~2.4k unique trials.
    """
    dialect, preds, cond_expansion, q_expansion, diag_expansions = _build_base_trial_site_stmt(
        db,
        condition=condition,
        phase=phase,
        country=country,
        patient=patient,
        query=query,
        expand_mesh=expand_mesh,
    )

    if bbox is not None:
        min_lon, min_lat, max_lon, max_lat = bbox
        preds.append(TrialSite.latitude.is_not(None))
        preds.append(TrialSite.longitude.is_not(None))
        preds.append(TrialSite.latitude.between(min_lat, max_lat))
        preds.append(TrialSite.longitude.between(min_lon, max_lon))

    stmt = (
        select(Trial, TrialSite)
        .join(TrialSite, TrialSite.nct_id == Trial.nct_id)
        .where(*preds)
        .options(
            load_only(
                Trial.nct_id,
                Trial.brief_title,
                Trial.overall_status,
                Trial.phases,
                Trial.primary_phase,
                Trial.conditions,
                Trial.primary_condition,
                Trial.min_age_years,
                Trial.max_age_years,
                Trial.sex,
                Trial.enrollment_count,
                Trial.last_update_post_date,
                Trial.mesh_terms,
                Trial.mesh_ancestors,
                Trial.mesh_ids,
            )
        )
    )

    rows = db.execute(stmt).all()

    hits: list[dict[str, Any]] = []
    cond_low = condition.strip().lower() if condition else ""
    q_low = query.strip().lower() if query else ""
    trial_cache: dict[str, tuple[Any, ...]] = {}
    has_patient_coords = (
        patient is not None and patient.latitude is not None and patient.longitude is not None
    )
    lab_score = (
        min(15.0, round(len(patient.lab_flags) * 3.75, 1))
        if (patient is not None and patient.lab_flags)
        else 5.0
    )

    for trial, site in rows:
        nct_id = trial.nct_id
        cached = trial_cache.get(nct_id)
        if cached is None:
            raw_terms, desc_ids, anc_ids, labels_by_id = _trial_mesh_profile(trial)
            all_trial_ids = desc_ids | anc_ids
            cond_ok = True
            if condition and expand_mesh and cond_expansion and cond_expansion["all_mesh_ids"]:
                if dialect != "postgresql":
                    literal_ok = (
                        cond_low in (trial.primary_condition or "").lower()
                        or cond_low in (trial.conditions or "").lower()
                    )
                    cond_ok = literal_ok or bool(all_trial_ids & set(cond_expansion["all_mesh_ids"]))

            q_syn: set[str] = set()
            q_hier: set[str] = set()
            q_mesh_labels: list[str] = []
            if query and expand_mesh and q_expansion and q_expansion["all_mesh_ids"]:
                q_syn = desc_ids & set(q_expansion["descriptor_ids"])
                q_hier = all_trial_ids & set(q_expansion["hierarchy_ids"])
                if q_syn:
                    q_mesh_labels = sorted(f"{labels_by_id.get(i, i)} [{i}]" for i in q_syn)
                elif q_hier:
                    q_mesh_labels = sorted(f"{labels_by_id.get(i, i)} [{i}]" for i in q_hier)

            cond_match = evaluate_condition_match(
                trial,
                patient,
                condition_filter=condition,
                expand_mesh=expand_mesh,
                cond_expansion=cond_expansion,
                diag_expansions=diag_expansions,
            )
            proto_eligible: bool | None = None
            proto_notes: list[str] = []
            if patient is not None:
                proto_eligible, proto_notes = check_protocol_gates(trial, patient)
            phase_score = _PHASE_WEIGHT.get(trial.primary_phase, 8.0)

            cached = (
                raw_terms if include_mesh_terms else [],
                cond_ok,
                q_syn,
                q_hier,
                q_mesh_labels,
                cond_match,
                proto_eligible,
                proto_notes,
                phase_score,
            )
            trial_cache[nct_id] = cached

        (
            raw_terms,
            cond_ok,
            q_syn,
            q_hier,
            q_mesh_labels,
            cond_match,
            proto_eligible,
            proto_notes,
            phase_score,
        ) = cached

        if not cond_ok:
            continue

        if query and expand_mesh and q_expansion and q_expansion["all_mesh_ids"]:
            if dialect != "postgresql":
                literal_q_ok = (
                    q_low in (trial.brief_title or "").lower()
                    or q_low in nct_id.lower()
                    or q_low in (site.facility or "").lower()
                )
                if not (literal_q_ok or q_syn or q_hier):
                    continue

        distance_km: float | None = None
        if has_patient_coords and site.latitude is not None and site.longitude is not None:
            distance_km = haversine_km(
                patient.latitude, patient.longitude, site.latitude, site.longitude
            )
        band = classify_distance_band(distance_km)

        if distance_band and band.lower() != distance_band.strip().lower():
            continue

        cond_score, match_type, matched_mesh_terms = cond_match
        if not matched_mesh_terms and q_mesh_labels:
            matched_mesh_terms = q_mesh_labels
            if match_type in {"none", "filter"} and q_expansion:
                match_type = "mesh_synonym" if q_syn else "mesh_hierarchy"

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

        fit_score = round(min(100.0, cond_score + phase_score + dist_score + lab_score), 1)
        breakdown = {
            "condition_match": cond_score,
            "phase_readiness": phase_score,
            "site_proximity": dist_score,
            "lab_readiness": lab_score,
        }

        hits.append(
            {
                "site_id": site.id,
                "nct_id": nct_id,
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
                "mesh_terms": raw_terms,
                "match_type": match_type,
                "matched_mesh_terms": matched_mesh_terms,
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
    return hits


def search_trials(
    db: Session,
    *,
    condition: str | None = None,
    phase: str | None = None,
    country: str | None = None,
    distance_band: str | None = None,
    patient: Patient | None = None,
    query: str | None = None,
    expand_mesh: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict[str, Any]], int]:
    """Search recruiting trials + sites, rank by fit_score, and paginate."""
    hits = _query_and_score_hits(
        db,
        condition=condition,
        phase=phase,
        country=country,
        distance_band=distance_band,
        patient=patient,
        query=query,
        expand_mesh=expand_mesh,
    )
    total = len(hits)
    start = (page - 1) * page_size
    end = start + page_size
    return hits[start:end], total


def _has_valid_coords(lat: Any, lon: Any) -> bool:
    return (
        isinstance(lat, (int, float))
        and isinstance(lon, (int, float))
        and math.isfinite(lat)
        and math.isfinite(lon)
        and -90.0 <= lat <= 90.0
        and -180.0 <= lon <= 180.0
    )


def parse_bbox(bbox: str | None) -> tuple[float, float, float, float] | None:
    """Parse and validate `min_lon,min_lat,max_lon,max_lat` bounding box string."""
    if bbox is None or not bbox.strip():
        return None
    parts = [p.strip() for p in bbox.split(",")]
    if len(parts) != 4:
        raise ValueError("bbox must contain exactly 4 comma-separated numbers: min_lon,min_lat,max_lon,max_lat.")
    try:
        min_lon, min_lat, max_lon, max_lat = (float(p) for p in parts)
    except ValueError as exc:
        raise ValueError("bbox values must be valid numbers.") from exc
    if not all(math.isfinite(v) for v in (min_lon, min_lat, max_lon, max_lat)):
        raise ValueError("bbox values must be finite numbers.")
    if not (-180.0 <= min_lon <= 180.0 and -180.0 <= max_lon <= 180.0):
        raise ValueError("bbox longitudes must be between -180 and 180.")
    if not (-90.0 <= min_lat <= 90.0 and -90.0 <= max_lat <= 90.0):
        raise ValueError("bbox latitudes must be between -90 and 90.")
    if min_lon >= max_lon or min_lat >= max_lat:
        raise ValueError("bbox must satisfy min_lon < max_lon and min_lat < max_lat.")
    return min_lon, min_lat, max_lon, max_lat


MAP_DETAIL_ZOOM = 10

_CLUSTER_CELL_DEG_BY_ZOOM: dict[int, float] = {
    0: 20.0,
    1: 16.0,
    2: 12.0,
    3: 8.0,
    4: 4.0,
    5: 2.0,
    6: 1.0,
    7: 0.5,
    8: 0.25,
    9: 0.125,
}


def cluster_cell_deg_for_zoom(zoom: int) -> float:
    """Return grid cell size in degrees for server-side clustering at `zoom`."""
    clamped = max(0, min(int(zoom), MAP_DETAIL_ZOOM - 1))
    return _CLUSTER_CELL_DEG_BY_ZOOM.get(clamped, 0.125)


def _aggregate_site_clusters(
    mappable: list[dict[str, Any]],
    *,
    zoom: int,
    cell_deg: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Group mappable sites into deterministic zoom-scaled grid clusters.

    Single-site buckets are emitted directly in `single_items` so isolated sites
    remain immediately clickable with full popups even at world zoom levels.
    Guarantee: sum(c["site_count"] for c in clusters) + len(single_items) == len(mappable).
    """
    buckets: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for pt in mappable:
        row = math.floor(pt["latitude"] / cell_deg)
        col = math.floor(pt["longitude"] / cell_deg)
        buckets.setdefault((row, col), []).append(pt)

    clusters: list[dict[str, Any]] = []
    single_items: list[dict[str, Any]] = []

    for (row, col), pts in buckets.items():
        if len(pts) == 1:
            single_items.append(pts[0])
            continue

        lats = [p["latitude"] for p in pts]
        lons = [p["longitude"] for p in pts]
        nct_ids = {p["nct_id"] for p in pts}
        eligible_n = sum(1 for p in pts if p["protocol_eligible"] is True)
        ineligible_n = sum(1 for p in pts if p["protocol_eligible"] is False)
        max_fit = max(p["fit_score"] for p in pts)

        # Pick most frequent "City, Country" (fallback to country) for readable cluster labels
        loc_counts: dict[str, int] = {}
        for p in pts:
            label = ", ".join(x for x in (p["city"], p["country"]) if x) or p["country"]
            loc_counts[label] = loc_counts.get(label, 0) + 1
        top_label = max(loc_counts.items(), key=lambda kv: (kv[1], kv[0]))[0]

        clusters.append(
            {
                "id": f"z{zoom}:{row}:{col}",
                "latitude": round(sum(lats) / len(lats), 4),
                "longitude": round(sum(lons) / len(lons), 4),
                "site_count": len(pts),
                "trial_count": len(nct_ids),
                "max_fit_score": round(float(max_fit), 1),
                "eligible_count": eligible_n,
                "ineligible_count": ineligible_n,
                "sample_location": top_label,
                "bounds": [
                    round(min(lons), 4),
                    round(min(lats), 4),
                    round(max(lons), 4),
                    round(max(lats), 4),
                ],
            }
        )

    clusters.sort(key=lambda c: (-c["site_count"], -c["max_fit_score"], c["id"]))
    return clusters, single_items


def _pg_sql_cluster_sites(
    db: Session,
    *,
    base_preds: list[Any],
    bbox: tuple[float, float, float, float] | None,
    zoom: int,
    cell_deg: float,
    limit: int,
) -> dict[str, Any] | None:
    """Fast PostgreSQL-native GROUP BY grid clustering for no-patient map overview queries.

    Returns None when mappable_sites <= limit (caller emits exact pins instead).
    """
    from sqlalchemy import case, func

    valid_coord_pred = (
        TrialSite.latitude.is_not(None)
        & TrialSite.longitude.is_not(None)
        & (TrialSite.latitude >= -90.0)
        & (TrialSite.latitude <= 90.0)
        & (TrialSite.longitude >= -180.0)
        & (TrialSite.longitude <= 180.0)
    )

    agg_row = db.execute(
        select(
            func.count(TrialSite.id),
            func.sum(case((valid_coord_pred, 0), else_=1)),
        )
        .select_from(TrialSite)
        .join(Trial, TrialSite.nct_id == Trial.nct_id)
        .where(*base_preds)
    ).one()
    total_matching_sites = int(agg_row[0] or 0)
    missing_coords_count = int(agg_row[1] or 0)

    map_preds = [*base_preds, valid_coord_pred]
    if bbox is not None:
        min_lon, min_lat, max_lon, max_lat = bbox
        map_preds.append(TrialSite.latitude.between(min_lat, max_lat))
        map_preds.append(TrialSite.longitude.between(min_lon, max_lon))
        mappable_sites = int(
            db.execute(
                select(func.count(TrialSite.id))
                .select_from(TrialSite)
                .join(Trial, TrialSite.nct_id == Trial.nct_id)
                .where(*map_preds)
            ).scalar_one()
            or 0
        )
    else:
        mappable_sites = total_matching_sites - missing_coords_count

    if mappable_sites <= limit:
        return None

    # Use integer buckets for deterministic IDs matching Python math.floor
    row_int = func.floor(TrialSite.latitude / cell_deg)
    col_int = func.floor(TrialSite.longitude / cell_deg)

    bucket_rows = db.execute(
        select(
            row_int.label("r"),
            col_int.label("c"),
            func.count(TrialSite.id).label("site_count"),
            func.count(func.distinct(Trial.nct_id)).label("trial_count"),
            func.avg(TrialSite.latitude).label("avg_lat"),
            func.avg(TrialSite.longitude).label("avg_lon"),
            func.min(TrialSite.latitude).label("min_lat"),
            func.max(TrialSite.latitude).label("max_lat"),
            func.min(TrialSite.longitude).label("min_lon"),
            func.max(TrialSite.longitude).label("max_lon"),
            func.min(TrialSite.country).label("sample_country"),
            func.min(TrialSite.city).label("sample_city"),
            func.min(TrialSite.id).label("only_site_id"),
        )
        .select_from(TrialSite)
        .join(Trial, TrialSite.nct_id == Trial.nct_id)
        .where(*map_preds)
        .group_by(row_int, col_int)
        .order_by(func.count(TrialSite.id).desc())
    ).all()

    clusters: list[dict[str, Any]] = []
    solo_ids: list[int] = []

    for br in bucket_rows:
        cnt = int(br.site_count)
        if cnt == 1:
            solo_ids.append(int(br.only_site_id))
            continue
        sample_loc = (
            ", ".join(x for x in (br.sample_city, br.sample_country) if x)
            or str(br.sample_country or "Unknown")
        )
        clusters.append(
            {
                "id": f"z{zoom}:{int(br.r)}:{int(br.c)}",
                "latitude": round(float(br.avg_lat), 4),
                "longitude": round(float(br.avg_lon), 4),
                "site_count": cnt,
                "trial_count": int(br.trial_count),
                "max_fit_score": 0.0,
                "eligible_count": 0,
                "ineligible_count": 0,
                "sample_location": sample_loc,
                "bounds": [
                    round(float(br.min_lon), 4),
                    round(float(br.min_lat), 4),
                    round(float(br.max_lon), 4),
                    round(float(br.max_lat), 4),
                ],
            }
        )

    single_items: list[dict[str, Any]] = []
    if solo_ids:
        solo_rows = db.execute(
            select(Trial, TrialSite)
            .join(TrialSite, TrialSite.nct_id == Trial.nct_id)
            .where(TrialSite.id.in_(solo_ids))
            .options(
                load_only(
                    Trial.nct_id,
                    Trial.brief_title,
                    Trial.primary_condition,
                    Trial.primary_phase,
                    Trial.phases,
                    Trial.conditions,
                    Trial.enrollment_count,
                )
            )
        ).all()
        for trial, site in solo_rows:
            phase_score = _PHASE_WEIGHT.get(trial.primary_phase, 8.0)
            fit_score = round(min(100.0, 20.0 + phase_score + 8.0 + 5.0), 1)
            single_items.append(
                {
                    "site_id": site.id,
                    "nct_id": trial.nct_id,
                    "brief_title": trial.brief_title,
                    "primary_condition": trial.primary_condition,
                    "primary_phase": trial.primary_phase,
                    "phases": trial.phases,
                    "facility": site.facility,
                    "city": site.city,
                    "country": site.country,
                    "latitude": float(site.latitude),
                    "longitude": float(site.longitude),
                    "enrollment_count": trial.enrollment_count,
                    "distance_km": None,
                    "distance_band": "Unknown",
                    "fit_score": fit_score,
                    "protocol_eligible": None,
                    "protocol_notes": [],
                    "match_type": "none",
                    "matched_mesh_terms": [],
                }
            )

    return {
        "mode": "clusters",
        "zoom": zoom,
        "cell_deg": cell_deg,
        "items": single_items,
        "clusters": clusters,
        "total_matching_sites": total_matching_sites,
        "mappable_sites": mappable_sites,
        "missing_coords_count": missing_coords_count,
        "truncated": False,
        "limit": limit,
        "patient_location": None,
    }


def get_map_sites(
    db: Session,
    *,
    condition: str | None = None,
    phase: str | None = None,
    country: str | None = None,
    distance_band: str | None = None,
    patient: Patient | None = None,
    query: str | None = None,
    expand_mesh: bool = False,
    bbox: tuple[float, float, float, float] | None = None,
    zoom: int | None = None,
    cluster: bool = True,
    limit: int = 500,
) -> dict[str, Any]:
    """Return map-ready sites or zoom-aware server-side clusters covering 100% of matches (FR-S02)."""
    # Fast PostgreSQL GROUP BY path for unfiltered/condition/phase/country/MeSH overview maps
    dialect = db.bind.dialect.name if db.bind is not None else ""
    if (
        dialect == "postgresql"
        and cluster
        and zoom is not None
        and zoom < MAP_DETAIL_ZOOM
        and patient is None
        and distance_band is None
    ):
        _, base_preds, _, _, _ = _build_base_trial_site_stmt(
            db,
            condition=condition,
            phase=phase,
            country=country,
            patient=None,
            query=query,
            expand_mesh=expand_mesh,
        )
        pg_result = _pg_sql_cluster_sites(
            db,
            base_preds=base_preds,
            bbox=bbox,
            zoom=zoom,
            cell_deg=cluster_cell_deg_for_zoom(zoom),
            limit=limit,
        )
        if pg_result is not None:
            return pg_result

    all_hits = _query_and_score_hits(
        db,
        condition=condition,
        phase=phase,
        country=country,
        distance_band=distance_band,
        patient=patient,
        query=query,
        expand_mesh=expand_mesh,
        bbox=bbox,
        include_mesh_terms=False,
    )

    if bbox is not None:
        # Compute accurate total & missing-coords counts across the non-bbox filter set
        from sqlalchemy import case, func

        dialect, base_preds, _, _, _ = _build_base_trial_site_stmt(
            db,
            condition=condition,
            phase=phase,
            country=country,
            patient=patient,
            query=query,
            expand_mesh=expand_mesh,
        )
        if dialect == "postgresql" and distance_band is None:
            agg_row = db.execute(
                select(
                    func.count(TrialSite.id),
                    func.sum(
                        case(
                            (
                                TrialSite.latitude.is_(None)
                                | TrialSite.longitude.is_(None)
                                | (TrialSite.latitude < -90.0)
                                | (TrialSite.latitude > 90.0)
                                | (TrialSite.longitude < -180.0)
                                | (TrialSite.longitude > 180.0),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                )
                .select_from(TrialSite)
                .join(Trial, TrialSite.nct_id == Trial.nct_id)
                .where(*base_preds)
            ).one()
            total_matching_sites = int(agg_row[0] or 0)
            missing_coords_count = int(agg_row[1] or 0)
        else:
            unbounded_hits = _query_and_score_hits(
                db,
                condition=condition,
                phase=phase,
                country=country,
                distance_band=distance_band,
                patient=patient,
                query=query,
                expand_mesh=expand_mesh,
                bbox=None,
                include_mesh_terms=False,
            )
            total_matching_sites = len(unbounded_hits)
            missing_coords_count = sum(
                1 for h in unbounded_hits if not _has_valid_coords(h["latitude"], h["longitude"])
            )
        mappable: list[dict[str, Any]] = []
        for h in all_hits:
            lat, lon = h["latitude"], h["longitude"]
            if not _has_valid_coords(lat, lon):
                continue
            mappable.append(
                {
                    "site_id": h["site_id"],
                    "nct_id": h["nct_id"],
                    "brief_title": h["brief_title"],
                    "primary_condition": h["primary_condition"],
                    "primary_phase": h["primary_phase"],
                    "phases": h["phases"],
                    "facility": h["facility"],
                    "city": h["city"],
                    "country": h["country"],
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "enrollment_count": h["enrollment_count"],
                    "distance_km": h["distance_km"],
                    "distance_band": h["distance_band"],
                    "fit_score": h["fit_score"],
                    "protocol_eligible": h["protocol_eligible"],
                    "protocol_notes": h["protocol_notes"],
                    "match_type": h["match_type"],
                    "matched_mesh_terms": h["matched_mesh_terms"],
                }
            )
    else:
        total_matching_sites = len(all_hits)
        mappable = []
        missing_coords_count = 0

        for h in all_hits:
            lat, lon = h["latitude"], h["longitude"]
            if not _has_valid_coords(lat, lon):
                missing_coords_count += 1
                continue
            mappable.append(
                {
                    "site_id": h["site_id"],
                    "nct_id": h["nct_id"],
                    "brief_title": h["brief_title"],
                    "primary_condition": h["primary_condition"],
                    "primary_phase": h["primary_phase"],
                    "phases": h["phases"],
                    "facility": h["facility"],
                    "city": h["city"],
                    "country": h["country"],
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "enrollment_count": h["enrollment_count"],
                    "distance_km": h["distance_km"],
                    "distance_band": h["distance_band"],
                    "fit_score": h["fit_score"],
                    "protocol_eligible": h["protocol_eligible"],
                    "protocol_notes": h["protocol_notes"],
                    "match_type": h["match_type"],
                    "matched_mesh_terms": h["matched_mesh_terms"],
                }
            )

    mappable_sites = len(mappable)
    patient_location: dict[str, Any] | None = None
    if patient is not None and _has_valid_coords(patient.latitude, patient.longitude):
        patient_location = {
            "city": patient.city,
            "country": patient.country,
            "latitude": float(patient.latitude),
            "longitude": float(patient.longitude),
        }

    use_clusters = (
        cluster
        and zoom is not None
        and zoom < MAP_DETAIL_ZOOM
        and mappable_sites > limit
    )
    if use_clusters:
        cell_deg = cluster_cell_deg_for_zoom(zoom)
        clusters, single_items = _aggregate_site_clusters(
            mappable, zoom=zoom, cell_deg=cell_deg
        )
        return {
            "mode": "clusters",
            "zoom": zoom,
            "cell_deg": cell_deg,
            "items": single_items,
            "clusters": clusters,
            "total_matching_sites": total_matching_sites,
            "mappable_sites": mappable_sites,
            "missing_coords_count": missing_coords_count,
            "truncated": False,
            "limit": limit,
            "patient_location": patient_location,
        }

    truncated = mappable_sites > limit
    return {
        "mode": "sites",
        "zoom": zoom,
        "cell_deg": None,
        "items": mappable[:limit],
        "clusters": [],
        "total_matching_sites": total_matching_sites,
        "mappable_sites": mappable_sites,
        "missing_coords_count": missing_coords_count,
        "truncated": truncated,
        "limit": limit,
        "patient_location": patient_location,
    }
