"""Idempotent loader from Silver/Gold DataFrames into PostgreSQL.

Uses PostgreSQL `INSERT ... ON CONFLICT DO UPDATE` so re-running the pipeline
for the same parameters updates rows in place and produces zero duplicates (AC-01).
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, text

logger = logging.getLogger(__name__)


def _clean_val(val: Any) -> Any:
    """Convert pandas NaN/NaT values to Python None for SQL inserts."""
    if pd.isna(val):
        return None
    return val


def _study_signature(row: dict[str, Any]) -> tuple[Any, ...]:
    """Compare key fields to detect new vs updated vs unchanged trials."""
    enroll = _clean_val(row.get("enrollment_count"))
    return (
        _clean_val(row.get("last_update_post_date")),
        _clean_val(row.get("overall_status")),
        int(enroll) if enroll is not None else None,
        _clean_val(row.get("eligibility_criteria")) or "",
    )


def classify_study_changes(
    studies_df: pd.DataFrame,
    existing_map: dict[str, tuple[Any, ...]],
) -> dict[str, list[str]]:
    """Classify incoming studies into new, updated, and unchanged NCT ID lists."""
    new_ids: list[str] = []
    updated_ids: list[str] = []
    unchanged_ids: list[str] = []

    if studies_df.empty:
        return {
            "new_nct_ids": new_ids,
            "updated_nct_ids": updated_ids,
            "unchanged_nct_ids": unchanged_ids,
            "changed_nct_ids": [],
        }

    for rec in studies_df.to_dict("records"):
        nct_id = str(rec["nct_id"])
        sig = _study_signature(rec)
        if nct_id not in existing_map:
            new_ids.append(nct_id)
        elif existing_map[nct_id] != sig:
            updated_ids.append(nct_id)
        else:
            unchanged_ids.append(nct_id)

    return {
        "new_nct_ids": new_ids,
        "updated_nct_ids": updated_ids,
        "unchanged_nct_ids": unchanged_ids,
        "changed_nct_ids": new_ids + updated_ids,
    }


def resolve_last_ingestion_date(database_url: str | None = None) -> str | None:
    """Read the latest completed pipeline run's ingestion_date from PostgreSQL."""
    db_url = database_url or os.getenv("DATABASE_URL")
    if not db_url:
        return None
    engine = create_engine(db_url, pool_pre_ping=True)
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT ingestion_date FROM pipeline_runs "
                "WHERE status = 'COMPLETED' ORDER BY id DESC LIMIT 1"
            )
        ).first()
    return str(row[0]) if row and row[0] else None


def load_to_postgres(
    silver: dict[str, pd.DataFrame],
    gold: dict[str, pd.DataFrame],
    dq_results: list[dict[str, Any]],
    ingestion_date: str,
    database_url: str | None = None,
    status: str = "COMPLETED",
    run_notes: str = "",
    incremental: bool = False,
    trigger_mode: str = "manual",
    since_date: str | None = None,
    chunks_reindexed_count: int = 0,
) -> dict[str, Any]:
    """Load Silver, Gold, pipeline run metadata, and DQ results into PostgreSQL idempotently."""
    db_url = database_url or os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL must be set to load data into PostgreSQL.")

    engine = create_engine(db_url, pool_pre_ping=True)
    studies_df = silver["studies"]
    sites_df = silver["sites"]
    elig_df = silver["eligibility"]
    summary_df = gold["condition_recruitment_summary"]

    counts: dict[str, Any] = {
        "trials": 0,
        "sites": 0,
        "eligibility_criteria": 0,
        "dq_checks": len(dq_results),
        "new_studies": 0,
        "updated_studies": 0,
        "unchanged_studies": 0,
        "changed_nct_ids": [],
    }

    with engine.begin() as conn:
        # 0) Classify incoming trials against existing PostgreSQL rows (FR-G01 diffing)
        existing_map: dict[str, tuple[Any, ...]] = {}
        if not studies_df.empty:
            incoming_ids = [str(x) for x in studies_df["nct_id"].tolist()]
            existing_rows = conn.execute(
                text(
                    "SELECT nct_id, last_update_post_date, overall_status, "
                    "enrollment_count, eligibility_criteria "
                    "FROM trials WHERE nct_id = ANY(:ids)"
                ),
                {"ids": incoming_ids},
            ).fetchall()
            for r in existing_rows:
                existing_map[str(r[0])] = (
                    r[1],
                    r[2],
                    int(r[3]) if r[3] is not None else None,
                    r[4] or "",
                )

        diff = classify_study_changes(studies_df, existing_map)
        changed_set = set(diff["changed_nct_ids"])
        counts["new_studies"] = len(diff["new_nct_ids"])
        counts["updated_studies"] = len(diff["updated_nct_ids"])
        counts["unchanged_studies"] = len(diff["unchanged_nct_ids"])
        counts["changed_nct_ids"] = diff["changed_nct_ids"]

        # 1) Upsert ONLY new/updated trials (leaves updated_at untouched on unchanged rows)
        if not studies_df.empty and changed_set:
            trial_sql = text(
                """
                INSERT INTO trials (
                    nct_id, brief_title, official_title, brief_summary, arms_interventions_text,
                    overall_status, phases, primary_phase, conditions, primary_condition,
                    mesh_terms, mesh_ancestors, mesh_ids,
                    eligibility_criteria, minimum_age_raw, maximum_age_raw,
                    min_age_years, max_age_years, sex, healthy_volunteers,
                    enrollment_count, last_update_post_date, ingestion_date
                ) VALUES (
                    :nct_id, :brief_title, :official_title, :brief_summary, :arms_interventions_text,
                    :overall_status, :phases, :primary_phase, :conditions, :primary_condition,
                    CAST(:mesh_terms AS jsonb), CAST(:mesh_ancestors AS jsonb), CAST(:mesh_ids AS jsonb),
                    :eligibility_criteria, :minimum_age_raw, :maximum_age_raw,
                    :min_age_years, :max_age_years, :sex, :healthy_volunteers,
                    :enrollment_count, :last_update_post_date, :ingestion_date
                )
                ON CONFLICT (nct_id) DO UPDATE SET
                    brief_title = EXCLUDED.brief_title,
                    official_title = EXCLUDED.official_title,
                    brief_summary = EXCLUDED.brief_summary,
                    arms_interventions_text = EXCLUDED.arms_interventions_text,
                    overall_status = EXCLUDED.overall_status,
                    phases = EXCLUDED.phases,
                    primary_phase = EXCLUDED.primary_phase,
                    conditions = EXCLUDED.conditions,
                    primary_condition = EXCLUDED.primary_condition,
                    mesh_terms = EXCLUDED.mesh_terms,
                    mesh_ancestors = EXCLUDED.mesh_ancestors,
                    mesh_ids = EXCLUDED.mesh_ids,
                    eligibility_criteria = EXCLUDED.eligibility_criteria,
                    minimum_age_raw = EXCLUDED.minimum_age_raw,
                    maximum_age_raw = EXCLUDED.maximum_age_raw,
                    min_age_years = EXCLUDED.min_age_years,
                    max_age_years = EXCLUDED.max_age_years,
                    sex = EXCLUDED.sex,
                    healthy_volunteers = EXCLUDED.healthy_volunteers,
                    enrollment_count = EXCLUDED.enrollment_count,
                    last_update_post_date = EXCLUDED.last_update_post_date,
                    ingestion_date = EXCLUDED.ingestion_date,
                    updated_at = NOW()
                """
            )
            trial_rows = []
            for rec in studies_df.to_dict("records"):
                if str(rec["nct_id"]) not in changed_set:
                    continue
                cleaned = {k: _clean_val(v) for k, v in rec.items()}
                for col in ("mesh_terms", "mesh_ancestors", "mesh_ids"):
                    raw_val = rec.get(col)
                    if isinstance(raw_val, (list, dict)):
                        cleaned[col] = json.dumps(raw_val, ensure_ascii=False)
                    elif isinstance(raw_val, str) and raw_val.strip():
                        cleaned[col] = raw_val
                    else:
                        cleaned[col] = "[]"
                trial_rows.append(cleaned)
            if trial_rows:
                conn.execute(trial_sql, trial_rows)
                counts["trials"] = len(trial_rows)

        # 2) Upsert sites (unique on nct_id, facility, city, country)
        if not sites_df.empty:
            site_sql = text(
                """
                INSERT INTO trial_sites (
                    nct_id, site_index, facility, city, state, country,
                    site_status, latitude, longitude
                ) VALUES (
                    :nct_id, :site_index, :facility, :city, :state, :country,
                    :site_status, :latitude, :longitude
                )
                ON CONFLICT (nct_id, facility, city_norm, country) DO UPDATE SET
                    site_index = EXCLUDED.site_index,
                    state = EXCLUDED.state,
                    site_status = EXCLUDED.site_status,
                    latitude = EXCLUDED.latitude,
                    longitude = EXCLUDED.longitude
                """
            )
            site_rows = []
            for rec in sites_df.to_dict("records"):
                site_rows.append(
                    {
                        "nct_id": rec["nct_id"],
                        "site_index": int(rec["site_index"]),
                        "facility": rec["facility"],
                        "city": _clean_val(rec["city"]),
                        "state": _clean_val(rec["state"]),
                        "country": rec["country"],
                        "site_status": rec["site_status"],
                        "latitude": _clean_val(rec["latitude"]),
                        "longitude": _clean_val(rec["longitude"]),
                    }
                )
            conn.execute(site_sql, site_rows)
            counts["sites"] = len(site_rows)

        # 3) Upsert eligibility bullets (unique on nct_id, criterion_index)
        if not elig_df.empty:
            elig_sql = text(
                """
                INSERT INTO eligibility_criteria (
                    nct_id, criterion_type, criterion_index, criterion_text
                ) VALUES (
                    :nct_id, :criterion_type, :criterion_index, :criterion_text
                )
                ON CONFLICT (nct_id, criterion_index) DO UPDATE SET
                    criterion_type = EXCLUDED.criterion_type,
                    criterion_text = EXCLUDED.criterion_text
                """
            )
            elig_rows = [
                {
                    "nct_id": rec["nct_id"],
                    "criterion_type": rec["criterion_type"],
                    "criterion_index": int(rec["criterion_index"]),
                    "criterion_text": rec["criterion_text"],
                }
                for rec in elig_df.to_dict("records")
            ]
            conn.execute(elig_sql, elig_rows)
            counts["eligibility_criteria"] = len(elig_rows)

        # 4) Refresh Gold condition_recruitment_summary table
        # In incremental mode, rebuild from FULL trial_search_view so unchanged trials are NEVER wiped!
        conn.execute(text("DELETE FROM condition_recruitment_summary"))
        if incremental:
            conn.execute(
                text(
                    """
                    INSERT INTO condition_recruitment_summary (
                        primary_condition, primary_phase, country,
                        trial_count, site_count, total_enrollment
                    )
                    SELECT
                        primary_condition,
                        primary_phase,
                        country,
                        COUNT(DISTINCT nct_id) AS trial_count,
                        COUNT(*) AS site_count,
                        COALESCE(SUM(enrollment_count), 0) AS total_enrollment
                    FROM trial_search_view
                    GROUP BY primary_condition, primary_phase, country
                    """
                )
            )
        elif not summary_df.empty:
            sum_sql = text(
                """
                INSERT INTO condition_recruitment_summary (
                    primary_condition, primary_phase, country,
                    trial_count, site_count, total_enrollment
                ) VALUES (
                    :primary_condition, :primary_phase, :country,
                    :trial_count, :site_count, :total_enrollment
                )
                """
            )
            sum_rows = [
                {
                    "primary_condition": str(rec["primary_condition"]),
                    "primary_phase": str(rec["primary_phase"]),
                    "country": str(rec["country"]),
                    "trial_count": int(rec["trial_count"]),
                    "site_count": int(rec["site_count"]),
                    "total_enrollment": int(rec["total_enrollment"])
                    if pd.notna(rec["total_enrollment"])
                    else 0,
                }
                for rec in summary_df.to_dict("records")
            ]
            conn.execute(sum_sql, sum_rows)

        # 5) Record pipeline run and persist all DQ check results
        run_id = conn.execute(
            text(
                """
                INSERT INTO pipeline_runs (
                    ingestion_date, status, trigger_mode, since_date,
                    studies_count, new_studies_count, updated_studies_count,
                    unchanged_studies_count, chunks_reindexed_count,
                    sites_count, criteria_count, dq_passed, notes, completed_at
                ) VALUES (
                    :ingestion_date, :status, :trigger_mode, :since_date,
                    :studies_count, :new_studies_count, :updated_studies_count,
                    :unchanged_studies_count, :chunks_reindexed_count,
                    :sites_count, :criteria_count, :dq_passed, :notes, :completed_at
                ) RETURNING id
                """
            ),
            {
                "ingestion_date": ingestion_date,
                "status": status,
                "trigger_mode": trigger_mode,
                "since_date": since_date,
                "studies_count": len(studies_df),
                "new_studies_count": counts["new_studies"],
                "updated_studies_count": counts["updated_studies"],
                "unchanged_studies_count": counts["unchanged_studies"],
                "chunks_reindexed_count": chunks_reindexed_count,
                "sites_count": counts["sites"],
                "criteria_count": counts["eligibility_criteria"],
                "dq_passed": all(r["passed"] for r in dq_results if r["severity"] == "error"),
                "notes": run_notes,
                "completed_at": datetime.now(timezone.utc),
            },
        ).scalar_one()

        if dq_results:
            dq_sql = text(
                """
                INSERT INTO dq_check_results (
                    pipeline_run_id, check_name, passed, failed_count,
                    total_count, severity, details
                ) VALUES (
                    :pipeline_run_id, :check_name, :passed, :failed_count,
                    :total_count, :severity, :details
                )
                """
            )
            conn.execute(
                dq_sql,
                [
                    {
                        "pipeline_run_id": run_id,
                        "check_name": r["check_name"],
                        "passed": r["passed"],
                        "failed_count": r["failed_count"],
                        "total_count": r["total_count"],
                        "severity": r["severity"],
                        "details": r["details"],
                    }
                    for r in dq_results
                ],
            )

    logger.info("PostgreSQL load complete (run_id=%s): %s", run_id, counts)
    return counts
