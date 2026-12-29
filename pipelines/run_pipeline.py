"""Single-command entrypoint for the TrialMatch Bronze -> Silver -> Gold pipeline.

Examples:
    # Full live run (fetch API -> Silver/Gold Delta tables -> DQ checks -> PostgreSQL)
    python pipelines/run_pipeline.py --all

    # Offline demo using the committed sample JSON (no internet required)
    python pipelines/run_pipeline.py --sample

    # Re-run Silver/Gold/DQ from already-fetched Bronze JSON without hitting API again
    python pipelines/run_pipeline.py --skip-fetch --date 2026-12-20
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv

from pipelines.build_gold import build_gold_tables
from pipelines.fetch_trials import DEFAULT_CONDITIONS, run_fetch
from pipelines.quality_checks import run_quality_checks
from pipelines.transform_silver import build_silver_tables, write_delta_table

logger = logging.getLogger(__name__)


def run_medallion_pipeline(
    data_dir: Path,
    ingestion_date: str,
    conditions: list[str],
    max_per_condition: int = 700,
    skip_fetch: bool = False,
    use_sample: bool = False,
    load_db: bool = False,
    write_delta: bool = True,
    updated_since: str | None = None,
    incremental: bool = False,
    trigger_mode: str = "manual",
) -> dict:
    """Execute Bronze -> Silver -> Gold -> DQ checks -> optional PostgreSQL load."""
    sample_file = Path("pipelines/data_sample/sample_studies.json")

    effective_since = updated_since
    if incremental and (not effective_since or effective_since == "auto"):
        from pipelines.load_postgres import resolve_last_ingestion_date

        effective_since = resolve_last_ingestion_date() or (
            date.today() - timedelta(days=7)
        ).isoformat()
        logger.info("Incremental refresh resolved updated_since=%s", effective_since)

    if use_sample:
        logger.info("Running pipeline in SAMPLE mode from %s", sample_file)
        bronze_source = sample_file
    elif skip_fetch:
        bronze_source = data_dir / "bronze"
        logger.info("Skipping API fetch; reading existing Bronze data from %s", bronze_source)
    else:
        fetch_stats = run_fetch(
            data_dir=data_dir,
            conditions=conditions,
            ingestion_date=ingestion_date,
            max_per_condition=max_per_condition,
            updated_since=effective_since,
        )
        logger.info("Fetch summary: %s", fetch_stats)
        bronze_source = data_dir / "bronze"

    # Silver
    silver = build_silver_tables(bronze_source=bronze_source, ingestion_date=ingestion_date)

    # Gold
    gold = build_gold_tables(silver)

    # Data quality checks
    dq_results = run_quality_checks(silver)
    passed_count = sum(1 for r in dq_results if r["passed"])
    logger.info("Data quality checks: %d/%d passed", passed_count, len(dq_results))
    for check in dq_results:
        icon = "PASS" if check["passed"] else "FAIL"
        logger.info("  [%s] %s — %s", icon, check["check_name"], check["details"])

    # Persist Silver & Gold as Delta tables locally (matching ADR-001)
    if write_delta:
        for table_name, df in silver.items():
            if not df.empty:
                write_delta_table(df, data_dir / "silver" / table_name)
        for table_name, df in gold.items():
            if not df.empty:
                write_delta_table(df, data_dir / "gold" / table_name)

        dq_out = data_dir / "gold" / "dq_check_results.json"
        dq_out.parent.mkdir(parents=True, exist_ok=True)
        dq_out.write_text(json.dumps(dq_results, indent=2), encoding="utf-8")

    db_counts = None
    if load_db:
        from pipelines.load_postgres import load_to_postgres

        mode_note = "sample" if use_sample else f"conditions={','.join(conditions)}"
        if effective_since:
            mode_note += f";since={effective_since}"
        db_counts = load_to_postgres(
            silver=silver,
            gold=gold,
            dq_results=dq_results,
            ingestion_date=ingestion_date,
            run_notes=mode_note,
            incremental=incremental,
            trigger_mode=trigger_mode,
            since_date=effective_since,
        )
        if write_delta and db_counts.get("changed_nct_ids") is not None:
            changed_out = data_dir / "gold" / "changed_nct_ids.json"
            changed_out.parent.mkdir(parents=True, exist_ok=True)
            changed_out.write_text(
                json.dumps(db_counts["changed_nct_ids"], indent=2), encoding="utf-8"
            )

    return {
        "ingestion_date": ingestion_date,
        "trigger_mode": trigger_mode,
        "since_date": effective_since,
        "silver_studies": len(silver["studies"]),
        "silver_sites": len(silver["sites"]),
        "silver_eligibility": len(silver["eligibility"]),
        "gold_search_rows": len(gold["trial_search_view"]),
        "gold_summary_rows": len(gold["condition_recruitment_summary"]),
        "dq_results": dq_results,
        "db_counts": db_counts,
    }


def main() -> None:
    load_dotenv()
    default_conditions = os.getenv("PIPELINE_CONDITIONS", ",".join(DEFAULT_CONDITIONS))
    default_data_dir = os.getenv("PIPELINE_DATA_DIR", "pipelines/data")
    default_max = int(os.getenv("PIPELINE_MAX_STUDIES_PER_CONDITION", "700"))

    parser = argparse.ArgumentParser(
        description="Run TrialMatch Bronze -> Silver -> Gold pipeline."
    )
    parser.add_argument(
        "--all", action="store_true", help="Fetch API, build Silver/Gold Delta, run DQ, and load DB"
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Run offline using pipelines/data_sample/sample_studies.json",
    )
    parser.add_argument(
        "--skip-fetch",
        action="store_true",
        help="Reuse existing Bronze files instead of calling API",
    )
    parser.add_argument(
        "--load-db", action="store_true", help="Load Gold/Silver/DQ results into PostgreSQL"
    )
    parser.add_argument(
        "--no-delta",
        action="store_true",
        help="Skip writing Delta tables (useful in lightweight tests)",
    )
    parser.add_argument("--data-dir", type=Path, default=Path(default_data_dir))
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--conditions", default=default_conditions)
    parser.add_argument("--max-per-condition", type=int, default=default_max)
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Fetch only changed studies since latest DB run (or 7 days ago) and preserve full summary",
    )
    parser.add_argument(
        "--updated-since",
        default=None,
        help="ISO date YYYY-MM-DD (or 'auto') for incremental ClinicalTrials.gov fetch",
    )
    parser.add_argument(
        "--trigger-mode",
        choices=["manual", "incremental", "scheduled_weekly"],
        default="manual",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]
    is_incremental = args.incremental or bool(args.updated_since)
    mode = (
        args.trigger_mode
        if args.trigger_mode != "manual"
        else ("incremental" if is_incremental else "manual")
    )

    result = run_medallion_pipeline(
        data_dir=args.data_dir,
        ingestion_date=args.date,
        conditions=conditions,
        max_per_condition=args.max_per_condition,
        skip_fetch=args.skip_fetch,
        use_sample=args.sample,
        load_db=args.all or args.load_db,
        write_delta=not args.no_delta,
        updated_since=args.updated_since,
        incremental=is_incremental,
        trigger_mode=mode,
    )
    print(json.dumps({k: v for k, v in result.items() if k != "dq_results"}, indent=2))


if __name__ == "__main__":
    main()
