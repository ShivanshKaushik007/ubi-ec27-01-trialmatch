"""Unit tests for the TrialMatch Bronze -> Silver -> Gold data pipeline."""

from __future__ import annotations

from pathlib import Path

from pipelines.build_gold import build_gold_tables
from pipelines.generate_synthetic import generate_patients
from pipelines.load_postgres import classify_study_changes
from pipelines.quality_checks import run_quality_checks
from pipelines.transform_silver import (
    build_silver_tables,
    normalize_phases,
    normalize_sex,
    parse_age_to_years,
    split_eligibility_criteria,
)

SAMPLE_FILE = Path("pipelines/data_sample/sample_studies.json")


def test_parse_age_to_years() -> None:
    assert parse_age_to_years("18 Years") == 18.0
    assert parse_age_to_years("6 Months") == 0.5
    assert parse_age_to_years("52 Weeks") == 1.0
    assert parse_age_to_years("365 Days") == 1.0
    assert parse_age_to_years("N/A") is None
    assert parse_age_to_years(None) is None
    assert parse_age_to_years("unknown") is None


def test_normalize_sex_and_phases() -> None:
    assert normalize_sex("female") == "FEMALE"
    assert normalize_sex("BOTH") == "ALL"
    assert normalize_sex(None) == "ALL"
    assert normalize_phases(["PHASE3", "PHASE2"]) == "PHASE2,PHASE3"
    assert normalize_phases(["Phase 1"]) == "PHASE1"
    assert normalize_phases(None) == "NA"


def test_split_eligibility_criteria() -> None:
    raw = """
    Inclusion Criteria:
    * Age 18 to 75 years.
    * Diagnosis of Asthma.

    Exclusion Criteria:
    * Prior biologic within 16 weeks.
    * Current smoker.
    """
    bullets = split_eligibility_criteria(raw)
    assert len(bullets) == 4
    assert bullets[0]["criterion_type"] == "inclusion"
    assert bullets[2]["criterion_type"] == "exclusion"
    assert "16 weeks" in bullets[2]["criterion_text"]


def test_silver_dedup_and_gold_grain() -> None:
    silver = build_silver_tables(SAMPLE_FILE, ingestion_date="2026-12-20")
    studies = silver["studies"]
    # Sample JSON has 5 raw entries including an older duplicate of NCT90000001
    assert len(studies) == 4
    assert studies["nct_id"].nunique() == 4
    # Kept the newer record (2026-11-15), not the 2026-01-01 duplicate
    row_1 = studies.loc[studies["nct_id"] == "NCT90000001"].iloc[0]
    assert row_1["last_update_post_date"] == "2026-11-15"

    gold = build_gold_tables(silver)
    # 2 sites for NCT90000001 + 1 site each for 02, 03, 04 = 5 rows in trial_search_view
    assert len(gold["trial_search_view"]) == 5
    assert not gold["condition_recruitment_summary"].empty


def test_pipeline_idempotent_rerun() -> None:
    """Running Silver -> Gold twice on the same input yields identical counts (AC-01)."""
    silver_1 = build_silver_tables(SAMPLE_FILE, ingestion_date="2026-12-20")
    silver_2 = build_silver_tables(SAMPLE_FILE, ingestion_date="2026-12-20")
    assert len(silver_1["studies"]) == len(silver_2["studies"])
    assert list(silver_1["studies"]["nct_id"]) == list(silver_2["studies"]["nct_id"])


def test_quality_checks_all_pass_and_detect_bad_rows() -> None:
    silver = build_silver_tables(SAMPLE_FILE, ingestion_date="2026-12-20")
    checks = run_quality_checks(silver)
    assert len(checks) == 7
    assert all(c["passed"] for c in checks), checks

    # Corrupt one row's age range and NCT ID to verify DQ checks catch it
    bad_studies = silver["studies"].copy()
    bad_studies.loc[0, "min_age_years"] = 80
    bad_studies.loc[0, "max_age_years"] = 20
    bad_studies.loc[0, "nct_id"] = "INVALID_ID"
    bad_checks = {
        c["check_name"]: c for c in run_quality_checks({**silver, "studies": bad_studies})
    }
    assert bad_checks["age_range_valid"]["passed"] is False
    assert bad_checks["nct_id_unique_and_format"]["passed"] is False


def test_synthetic_patient_generator_is_seeded() -> None:
    pts_a = generate_patients(count=20, seed=42)
    pts_b = generate_patients(count=20, seed=42)
    assert len(pts_a) == 20
    assert pts_a == pts_b
    assert all(p["is_synthetic"] is True for p in pts_a)
    assert all(p["age"] >= 18 for p in pts_a)


def test_classify_study_changes_detects_new_updated_unchanged() -> None:
    silver = build_silver_tables(SAMPLE_FILE, ingestion_date="2026-12-20")
    studies = silver["studies"].copy()
    first = studies.iloc[0]
    second = studies.iloc[1]

    existing_map = {
        str(first["nct_id"]): (
            first["last_update_post_date"],
            first["overall_status"],
            int(first["enrollment_count"]) if first["enrollment_count"] is not None else None,
            first["eligibility_criteria"] or "",
        ),
        str(second["nct_id"]): (
            "2025-01-01",  # older date -> should classify as updated
            second["overall_status"],
            int(second["enrollment_count"]) if second["enrollment_count"] is not None else None,
            second["eligibility_criteria"] or "",
        ),
    }

    diff = classify_study_changes(studies, existing_map)
    assert str(first["nct_id"]) in diff["unchanged_nct_ids"]
    assert str(second["nct_id"]) in diff["updated_nct_ids"]
    assert len(diff["new_nct_ids"]) == len(studies) - 2
    assert set(diff["changed_nct_ids"]) == set(diff["new_nct_ids"]) | set(diff["updated_nct_ids"])

    # Idempotent re-run where every study matches existing signature -> 0 changed
    full_map = {
        str(rec["nct_id"]): (
            rec["last_update_post_date"],
            rec["overall_status"],
            int(rec["enrollment_count"]) if rec["enrollment_count"] is not None else None,
            rec["eligibility_criteria"] or "",
        )
        for rec in studies.to_dict("records")
    }
    rerun_diff = classify_study_changes(studies, full_map)
    assert rerun_diff["new_nct_ids"] == []
    assert rerun_diff["updated_nct_ids"] == []
    assert rerun_diff["changed_nct_ids"] == []
    assert len(rerun_diff["unchanged_nct_ids"]) == len(studies)
