"""Gold Layer: Build business-ready tables consumed by the FastAPI API and dashboards.

Tables built (matching Section 6.4):
1. trial_search_view             — one row per recruiting trial and site (fast filtering + map-ready)
2. condition_recruitment_summary — aggregated counts by condition, phase, and country
"""

from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)


def build_gold_tables(silver: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Build Gold DataFrames from Silver DataFrames."""
    studies_df = silver["studies"].copy()
    sites_df = silver["sites"].copy()

    if studies_df.empty:
        return {
            "trial_search_view": pd.DataFrame(),
            "condition_recruitment_summary": pd.DataFrame(),
        }

    recruiting_df = studies_df[studies_df["overall_status"] == "RECRUITING"].copy()

    # Keep only columns needed for fast trial search & map-ready site listing
    study_cols = [
        "nct_id",
        "brief_title",
        "overall_status",
        "phases",
        "primary_phase",
        "conditions",
        "primary_condition",
        "min_age_years",
        "max_age_years",
        "sex",
        "enrollment_count",
        "last_update_post_date",
        "ingestion_date",
        *[c for c in ("mesh_terms", "mesh_ancestors", "mesh_ids") if c in recruiting_df.columns],
    ]
    site_cols = [
        "nct_id",
        "site_index",
        "facility",
        "city",
        "state",
        "country",
        "site_status",
        "latitude",
        "longitude",
    ]

    if sites_df.empty:
        trial_search_view = recruiting_df[study_cols].copy()
        for col in [
            "site_index",
            "facility",
            "city",
            "state",
            "country",
            "site_status",
            "latitude",
            "longitude",
        ]:
            trial_search_view[col] = None
    else:
        trial_search_view = recruiting_df[study_cols].merge(
            sites_df[site_cols],
            on="nct_id",
            how="inner",
        )

    trial_search_view = trial_search_view.drop_duplicates(
        subset=["nct_id", "facility", "city", "country"], keep="first"
    ).reset_index(drop=True)

    # Aggregate recruiting trial & site counts by condition, phase, and country
    if trial_search_view.empty:
        summary_df = pd.DataFrame(
            columns=[
                "primary_condition",
                "primary_phase",
                "country",
                "trial_count",
                "site_count",
                "total_enrollment",
            ]
        )
    else:
        summary_df = (
            trial_search_view.groupby(
                ["primary_condition", "primary_phase", "country"],
                dropna=False,
                as_index=False,
            )
            .agg(
                trial_count=("nct_id", "nunique"),
                site_count=("facility", "count"),
                total_enrollment=("enrollment_count", "sum"),
            )
            .sort_values(["trial_count", "site_count"], ascending=False)
            .reset_index(drop=True)
        )

    logger.info(
        "Gold built: trial_search_view=%d rows, condition_recruitment_summary=%d rows",
        len(trial_search_view),
        len(summary_df),
    )
    return {
        "trial_search_view": trial_search_view,
        "condition_recruitment_summary": summary_df,
    }
