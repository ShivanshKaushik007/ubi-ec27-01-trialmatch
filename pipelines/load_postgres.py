"""Idempotent loader from Silver/Gold DataFrames into PostgreSQL.

Uses PostgreSQL `INSERT ... ON CONFLICT DO UPDATE` so re-running the pipeline
for the same parameters updates rows in place and produces zero duplicates (AC-01).
"""

from __future__ import annotations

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


def load_to_postgres(
    silver: dict[str, pd.DataFrame],
    gold: dict[str, pd.DataFrame],
    dq_results: list[dict[str, Any]],
    ingestion_date: str,
    database_url: str | None = None,
    status: str = "COMPLETED",
    run_notes: str = "",
) -> dict[str, int]:
    """Load Silver, Gold, pipeline run metadata, and DQ results into PostgreSQL idempotently."""
    db_url = database_url or os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL must be set to load data into PostgreSQL.")

    engine = create_engine(db_url, pool_pre_ping=True)
    studies_df = silver["studies"]
    sites_df = silver["sites"]
    elig_df = silver["eligibility"]
    summary_df = gold["condition_recruitment_summary"]

    counts = {"trials": 0, "sites": 0, "eligibility_criteria": 0, "dq_checks": len(dq_results)}

    with engine.begin() as conn:
        # 1) Upsert trials by nct_id
        if not studies_df.empty:
            trial_sql = text(
                """
                INSERT INTO trials (
                    nct_id, brief_title, official_title, brief_summary, arms_interventions_text,
                    overall_status, phases, primary_phase, conditions, primary_condition,
                    eligibility_criteria, minimum_age_raw, maximum_age_raw,
                    min_age_years, max_age_years, sex, healthy_volunteers,
                    enrollment_count, last_update_post_date, ingestion_date
                ) VALUES (
                    :nct_id, :brief_title, :official_title, :brief_summary, :arms_interventions_text,
                    :overall_status, :phases, :primary_phase, :conditions, :primary_condition,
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
            trial_rows = [
                {k: _clean_val(v) for k, v in rec.items()} for rec in studies_df.to_dict("records")
            ]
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
        conn.execute(text("DELETE FROM condition_recruitment_summary"))
        if not summary_df.empty:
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
                    ingestion_date, status, studies_count, sites_count,
                    criteria_count, dq_passed, notes, completed_at
                ) VALUES (
                    :ingestion_date, :status, :studies_count, :sites_count,
                    :criteria_count, :dq_passed, :notes, :completed_at
                ) RETURNING id
                """
            ),
            {
                "ingestion_date": ingestion_date,
                "status": status,
                "studies_count": counts["trials"],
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
