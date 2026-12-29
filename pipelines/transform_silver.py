"""Silver Layer: Parse, normalize, flatten, and deduplicate Bronze JSON into clean tables.

Outputs three Silver Delta tables (plus optional CSV/Parquet inspection):
1. studies     — one deduplicated row per trial (NCT ID)
2. sites       — one row per trial site location (facility, city, country, lat/lon)
3. eligibility — one row per individual criterion bullet (for RAG + Pre-Screening Agent)

Key transformations (FR-M02):
- Parse `minimumAge` / `maximumAge` strings ("18 Years", "6 Months") into numeric years
- Normalize `sex` -> ALL | MALE | FEMALE
- Normalize `phases` -> PHASE1 | PHASE2 | PHASE3 | PHASE4 | EARLY_PHASE1 | NA
- Keep raw `eligibility_criteria` text unchanged alongside split inclusion/exclusion bullets
- Deduplicate by `nct_id`, keeping the latest `last_update_post_date`
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

import pandas as pd

from pipelines.mesh import map_study_conditions_to_mesh

logger = logging.getLogger(__name__)

# Unit conversion factors to convert age strings to years
_AGE_UNIT_TO_YEARS: dict[str, float] = {
    "year": 1.0,
    "years": 1.0,
    "yr": 1.0,
    "yrs": 1.0,
    "month": 1.0 / 12.0,
    "months": 1.0 / 12.0,
    "week": 1.0 / 52.0,
    "weeks": 1.0 / 52.0,
    "day": 1.0 / 365.0,
    "days": 1.0 / 365.0,
    "hour": 1.0 / 8760.0,
    "hours": 1.0 / 8760.0,
    "minute": 1.0 / 525600.0,
    "minutes": 1.0 / 525600.0,
}

_AGE_PATTERN = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([a-zA-Z]+)\s*$")

_PHASE_MAP: dict[str, str] = {
    "EARLY_PHASE1": "EARLY_PHASE1",
    "EARLY PHASE 1": "EARLY_PHASE1",
    "PHASE1": "PHASE1",
    "PHASE 1": "PHASE1",
    "PHASE2": "PHASE2",
    "PHASE 2": "PHASE2",
    "PHASE3": "PHASE3",
    "PHASE 3": "PHASE3",
    "PHASE4": "PHASE4",
    "PHASE 4": "PHASE4",
    "NA": "NA",
    "NOT_APPLICABLE": "NA",
    "NOT APPLICABLE": "NA",
}

_SEX_MAP: dict[str, str] = {
    "ALL": "ALL",
    "BOTH": "ALL",
    "MALE": "MALE",
    "MEN": "MALE",
    "FEMALE": "FEMALE",
    "WOMEN": "FEMALE",
}

_INCLUSION_HEADER = re.compile(r"^\s*inclusion\s+criteria\s*:?\s*$", re.IGNORECASE)
_EXCLUSION_HEADER = re.compile(r"^\s*exclusion\s+criteria\s*:?\s*$", re.IGNORECASE)
_BULLET_PREFIX = re.compile(r"^\s*(?:[-*•]+|\d+[.)]|[a-zA-Z][.)])\s+")


def parse_age_to_years(age_str: str | None) -> float | None:
    """Parse a ClinicalTrials.gov age string (e.g., '18 Years', '6 Months') into years.

    Returns None when the string is missing, 'N/A', or unparseable.
    """
    if not age_str:
        return None
    cleaned = str(age_str).strip()
    if not cleaned or cleaned.upper() in {"N/A", "NA", "NONE", "NOT APPLICABLE"}:
        return None

    match = _AGE_PATTERN.match(cleaned)
    if not match:
        return None

    value = float(match.group(1))
    unit = match.group(2).lower()
    factor = _AGE_UNIT_TO_YEARS.get(unit)
    if factor is None:
        return None
    return round(value * factor, 2)


def normalize_sex(sex_str: str | None) -> str:
    """Normalize sex values into the standard set: ALL, MALE, or FEMALE."""
    if not sex_str:
        return "ALL"
    cleaned = str(sex_str).strip().upper()
    return _SEX_MAP.get(cleaned, "ALL")


def normalize_phases(phases: list[str] | None) -> str:
    """Normalize a list of study phases into a sorted comma-separated string (e.g. 'PHASE2,PHASE3')."""
    if not phases:
        return "NA"
    normalized = sorted(
        {_PHASE_MAP.get(str(p).strip().upper(), str(p).strip().upper()) for p in phases if p}
    )
    return ",".join(normalized) if normalized else "NA"


def normalize_status(status_str: str | None) -> str:
    """Normalize overall study status to uppercase underscore form."""
    if not status_str:
        return "UNKNOWN"
    return re.sub(r"\s+", "_", str(status_str).strip().upper())


def split_eligibility_criteria(raw_text: str | None) -> list[dict[str, Any]]:
    """Split raw free-text eligibility criteria into bullet-level records.

    Why chunk by bullet?
    In clinical trials, each bullet is usually one self-contained medical rule
    (e.g. 'HbA1c >= 7.0%' or 'No prior chemotherapy'). Keeping one bullet per row
    makes both RAG citations and the Pre-Screening Agent table exact and auditable.
    """
    if not raw_text or not str(raw_text).strip():
        return []

    lines = str(raw_text).splitlines()
    current_type = "general"
    bullets: list[dict[str, Any]] = []
    buffer: list[str] = []

    def flush() -> None:
        text = " ".join(part.strip() for part in buffer if part.strip()).strip()
        if text:
            bullets.append(
                {
                    "criterion_type": current_type,
                    "criterion_index": len(bullets) + 1,
                    "criterion_text": text,
                }
            )
        buffer.clear()

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush()
            continue

        if _INCLUSION_HEADER.match(stripped):
            flush()
            current_type = "inclusion"
            continue

        if _EXCLUSION_HEADER.match(stripped):
            flush()
            current_type = "exclusion"
            continue

        if _BULLET_PREFIX.match(line):
            flush()
            cleaned_line = _BULLET_PREFIX.sub("", line).strip()
            if cleaned_line:
                buffer.append(cleaned_line)
        else:
            # Handle lines that start with a sub-heading like "Key Inclusion Criteria:"
            if re.search(r"inclusion\s+criteria", stripped, re.IGNORECASE) and len(stripped) < 40:
                flush()
                current_type = "inclusion"
                continue
            if re.search(r"exclusion\s+criteria", stripped, re.IGNORECASE) and len(stripped) < 40:
                flush()
                current_type = "exclusion"
                continue
            if buffer:
                buffer.append(stripped)
            else:
                buffer.append(stripped)

    flush()
    return bullets


def _extract_arms_text(protocol: dict[str, Any]) -> str:
    """Flatten arm groups and interventions into readable text for the RAG corpus."""
    arms_module = protocol.get("armsInterventionsModule", {}) or {}
    parts: list[str] = []
    for arm in arms_module.get("armGroups", []) or []:
        label = arm.get("label", "")
        arm_type = arm.get("type", "")
        desc = arm.get("description", "")
        parts.append(f"Arm: {label} ({arm_type}). {desc}".strip())
    for item in arms_module.get("interventions", []) or []:
        name = item.get("name", "")
        itype = item.get("type", "")
        desc = item.get("description", "")
        parts.append(f"Intervention: {name} ({itype}). {desc}".strip())
    return "\n".join(p for p in parts if p)


def flatten_study(
    study: dict[str, Any], ingestion_date: str, condition_query: str = ""
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Flatten one raw ClinicalTrials.gov v2 study JSON into (study_row, site_rows, criterion_rows)."""
    protocol = study.get("protocolSection", {}) or {}
    ident = protocol.get("identificationModule", {}) or {}
    status_mod = protocol.get("statusModule", {}) or {}
    design_mod = protocol.get("designModule", {}) or {}
    cond_mod = protocol.get("conditionsModule", {}) or {}
    desc_mod = protocol.get("descriptionModule", {}) or {}
    elig_mod = protocol.get("eligibilityModule", {}) or {}
    contacts_mod = protocol.get("contactsLocationsModule", {}) or {}

    nct_id = str(ident.get("nctId", "")).strip().upper()
    brief_title = str(ident.get("briefTitle", "")).strip()
    official_title = str(ident.get("officialTitle", "")).strip()
    brief_summary = str(desc_mod.get("briefSummary", "")).strip()
    overall_status = normalize_status(status_mod.get("overallStatus"))
    phases_str = normalize_phases(design_mod.get("phases"))
    primary_phase = phases_str.split(",")[0]
    conditions_list = [str(c).strip() for c in (cond_mod.get("conditions") or []) if str(c).strip()]
    conditions_joined = " | ".join(conditions_list)

    raw_elig_text = str(elig_mod.get("eligibilityCriteria", "") or "").strip()
    min_age_raw = elig_mod.get("minimumAge")
    max_age_raw = elig_mod.get("maximumAge")
    min_age_years = parse_age_to_years(min_age_raw)
    max_age_years = parse_age_to_years(max_age_raw)
    sex = normalize_sex(elig_mod.get("sex"))
    healthy_volunteers = bool(elig_mod.get("healthyVolunteers", False))

    last_update_raw = status_mod.get("lastUpdatePostDateStruct", {}) or {}
    last_update_date = str(last_update_raw.get("date", "") or "").strip() or None
    enrollment_info = design_mod.get("enrollmentInfo", {}) or {}
    enrollment_count = enrollment_info.get("count")

    arms_text = _extract_arms_text(protocol)
    primary_condition = condition_query or (conditions_list[0] if conditions_list else "Unknown")
    mesh = map_study_conditions_to_mesh(study, conditions_list, primary_condition)

    study_row = {
        "nct_id": nct_id,
        "brief_title": brief_title,
        "official_title": official_title or None,
        "brief_summary": brief_summary or None,
        "arms_interventions_text": arms_text or None,
        "overall_status": overall_status,
        "phases": phases_str,
        "primary_phase": primary_phase,
        "conditions": conditions_joined,
        "primary_condition": primary_condition,
        "mesh_terms": mesh["mesh_terms"],
        "mesh_ancestors": mesh["mesh_ancestors"],
        "mesh_ids": mesh["mesh_ids"],
        "eligibility_criteria": raw_elig_text,
        "minimum_age_raw": str(min_age_raw).strip() if min_age_raw else None,
        "maximum_age_raw": str(max_age_raw).strip() if max_age_raw else None,
        "min_age_years": min_age_years,
        "max_age_years": max_age_years,
        "sex": sex,
        "healthy_volunteers": healthy_volunteers,
        "enrollment_count": int(enrollment_count) if enrollment_count is not None else None,
        "last_update_post_date": last_update_date,
        "ingestion_date": ingestion_date,
    }

    site_rows: list[dict[str, Any]] = []
    for idx, loc in enumerate(contacts_mod.get("locations") or [], start=1):
        geo = loc.get("geoPoint") or {}
        facility = str(loc.get("facility", "") or "").strip() or f"Site {idx}"
        city = str(loc.get("city", "") or "").strip() or None
        state = str(loc.get("state", "") or "").strip() or None
        country = str(loc.get("country", "") or "").strip() or "Unknown"
        site_status = normalize_status(loc.get("status") or overall_status)
        site_rows.append(
            {
                "nct_id": nct_id,
                "site_index": idx,
                "facility": facility,
                "city": city,
                "state": state,
                "country": country,
                "site_status": site_status,
                "latitude": float(geo["lat"]) if geo.get("lat") is not None else None,
                "longitude": float(geo["lon"]) if geo.get("lon") is not None else None,
                "ingestion_date": ingestion_date,
            }
        )

    criterion_rows: list[dict[str, Any]] = []
    for bullet in split_eligibility_criteria(raw_elig_text):
        criterion_rows.append(
            {
                "nct_id": nct_id,
                "criterion_type": bullet["criterion_type"],
                "criterion_index": bullet["criterion_index"],
                "criterion_text": bullet["criterion_text"],
                "ingestion_date": ingestion_date,
            }
        )

    return study_row, site_rows, criterion_rows


def load_bronze_studies(
    bronze_dir: Path, ingestion_date: str | None = None
) -> list[tuple[dict[str, Any], str, str]]:
    """Read raw study JSON envelopes from Bronze directory (or a single sample JSON file)."""
    if bronze_dir.is_file():
        files = [bronze_dir]
    else:
        search_root = (
            bronze_dir / f"ingestion_date={ingestion_date}"
            if ingestion_date and (bronze_dir / f"ingestion_date={ingestion_date}").exists()
            else bronze_dir
        )
        files = sorted(search_root.rglob("*.json"))

    records: list[tuple[dict[str, Any], str, str]] = []
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        # Support both our wrapped Bronze envelope and raw ClinicalTrials.gov responses
        if "raw_response" in data:
            ing_date = str(data.get("ingestion_date", ingestion_date or ""))
            cond_query = str(data.get("condition_query", ""))
            studies = data["raw_response"].get("studies", [])
        else:
            ing_date = str(ingestion_date or "sample")
            cond_query = ""
            studies = data.get("studies", [data] if "protocolSection" in data else [])

        for study in studies:
            records.append((study, ing_date, cond_query))
    return records


def build_silver_tables(
    bronze_source: Path,
    ingestion_date: str | None = None,
) -> dict[str, pd.DataFrame]:
    """Transform Bronze JSON into deduplicated Silver DataFrames: studies, sites, eligibility."""
    raw_records = load_bronze_studies(bronze_source, ingestion_date=ingestion_date)
    study_rows: list[dict[str, Any]] = []
    site_rows: list[dict[str, Any]] = []
    elig_rows: list[dict[str, Any]] = []

    for raw_study, ing_date, cond_query in raw_records:
        s_row, locs, crits = flatten_study(raw_study, ing_date, cond_query)
        if not s_row["nct_id"]:
            continue
        study_rows.append(s_row)
        # Tag each child record with its source snapshot date so stale duplicates never leak sites/bullets
        snap_date = s_row["last_update_post_date"] or ""
        for loc in locs:
            loc["_snap_date"] = snap_date
            site_rows.append(loc)
        for crit in crits:
            crit["_snap_date"] = snap_date
            elig_rows.append(crit)

    studies_df = pd.DataFrame(study_rows)
    sites_df = pd.DataFrame(site_rows)
    elig_df = pd.DataFrame(elig_rows)

    if not studies_df.empty:
        # Deduplicate deterministically: keep latest last_update_post_date per nct_id
        studies_df["_sort_date"] = pd.to_datetime(
            studies_df["last_update_post_date"], errors="coerce"
        )
        studies_df = (
            studies_df.sort_values(
                ["nct_id", "_sort_date"], ascending=[True, False], na_position="last"
            )
            .drop_duplicates(subset=["nct_id"], keep="first")
            .drop(columns=["_sort_date"])
            .reset_index(drop=True)
        )
        latest_snap = dict(
            zip(studies_df["nct_id"], studies_df["last_update_post_date"].fillna(""), strict=True)
        )

        if not sites_df.empty:
            sites_df = sites_df[sites_df["nct_id"].map(latest_snap) == sites_df["_snap_date"]].drop(
                columns=["_snap_date"]
            )

        if not elig_df.empty:
            elig_df = elig_df[elig_df["nct_id"].map(latest_snap) == elig_df["_snap_date"]].drop(
                columns=["_snap_date"]
            )

    if not sites_df.empty:
        sites_df = sites_df.drop_duplicates(
            subset=["nct_id", "facility", "city", "country"], keep="first"
        ).reset_index(drop=True)

    if not elig_df.empty:
        elig_df = elig_df.drop_duplicates(
            subset=["nct_id", "criterion_index"], keep="first"
        ).reset_index(drop=True)

    logger.info(
        "Silver built: %d studies, %d sites, %d eligibility bullets",
        len(studies_df),
        len(sites_df),
        len(elig_df),
    )
    return {"studies": studies_df, "sites": sites_df, "eligibility": elig_df}


def write_delta_table(df: pd.DataFrame, target_dir: Path, mode: str = "overwrite") -> None:
    """Write a pandas DataFrame as a Delta Lake table (requires `deltalake`)."""
    from deltalake import write_deltalake

    # Serialize nested list/dict columns (e.g. mesh_terms) as JSON strings so Delta/PyArrow
    # never fails on empty lists or heterogeneous struct inference.
    export_df = df.copy()
    for col in ("mesh_terms", "mesh_ancestors", "mesh_ids"):
        if col in export_df.columns:
            export_df[col] = export_df[col].apply(
                lambda v: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else (v or "[]")
            )

    target_dir.mkdir(parents=True, exist_ok=True)
    write_deltalake(str(target_dir), export_df, mode=mode, schema_mode="overwrite")
    logger.info("Wrote Delta table %s (%d rows)", target_dir, len(export_df))
