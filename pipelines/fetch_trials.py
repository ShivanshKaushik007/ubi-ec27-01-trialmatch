"""Bronze Layer: Fetch raw recruiting studies from ClinicalTrials.gov API v2.

Saves each API page verbatim as JSON partitioned by ingestion date:
    <data_dir>/bronze/ingestion_date=YYYY-MM-DD/<condition_slug>/page_0001.json

Why keep raw JSON untouched in Bronze?
- Full auditability and replayability: if we later change a parsing rule in Silver,
  we can re-run Silver from Bronze without hitting the public API again.
- Idempotency: re-running for the same date/conditions overwrites the same page files.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import time
from datetime import date
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger(__name__)

API_BASE_URL = "https://clinicaltrials.gov/api/v2/studies"
DEFAULT_CONDITIONS = ["Asthma", "Type 2 Diabetes", "Breast Cancer", "Hypertension"]
PAGE_SIZE = 100


def slugify(text: str) -> str:
    """Convert a condition name like 'Type 2 Diabetes' into 'type_2_diabetes'."""
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def fetch_condition_pages(
    condition: str,
    bronze_dir: Path,
    ingestion_date: str,
    max_studies: int = 700,
    request_timeout: int = 30,
    sleep_seconds: float = 0.25,
    session: requests.Session | None = None,
    updated_since: str | None = None,
) -> dict[str, Any]:
    """Fetch paginated recruiting studies for one condition and save raw Bronze JSON pages."""
    client = session or requests.Session()
    cond_slug = slugify(condition)
    out_dir = bronze_dir / f"ingestion_date={ingestion_date}" / cond_slug

    # Idempotency: clear old pages for this exact date + condition before rewriting
    if out_dir.exists():
        for old_file in out_dir.glob("page_*.json"):
            old_file.unlink()
    out_dir.mkdir(parents=True, exist_ok=True)

    params: dict[str, Any] = {
        "query.cond": condition,
        "filter.overallStatus": "RECRUITING",
        "pageSize": min(PAGE_SIZE, max_studies),
    }
    if updated_since:
        params["filter.advanced"] = f"AREA[LastUpdatePostDate]RANGE[{updated_since},MAX]"

    page_num = 0
    total_fetched = 0
    next_token: str | None = None

    while total_fetched < max_studies:
        if next_token:
            params["pageToken"] = next_token

        remaining = max_studies - total_fetched
        params["pageSize"] = min(PAGE_SIZE, remaining)

        response = client.get(API_BASE_URL, params=params, timeout=request_timeout)
        response.raise_for_status()
        payload = response.json()

        studies = payload.get("studies", [])
        if updated_since:
            # Local cutoff safeguard in case upstream returns boundary/older rows
            studies = [
                st
                for st in studies
                if (
                    str(
                        (
                            (st.get("protocolSection") or {})
                            .get("statusModule", {})
                            .get("lastUpdatePostDateStruct", {})
                            .get("date")
                        )
                        or ""
                    )
                    >= updated_since
                )
            ]
            payload = {**payload, "studies": studies}
        if not studies:
            break

        page_num += 1
        page_path = out_dir / f"page_{page_num:04d}.json"
        # Save exact raw response plus lightweight ingestion metadata wrapper
        envelope = {
            "source_url": response.url,
            "condition_query": condition,
            "ingestion_date": ingestion_date,
            "page_number": page_num,
            "raw_response": payload,
        }
        page_path.write_text(json.dumps(envelope, ensure_ascii=False), encoding="utf-8")

        total_fetched += len(studies)
        next_token = payload.get("nextPageToken")
        logger.info(
            "Bronze [%s] page %d: fetched %d studies (running total: %d)",
            condition,
            page_num,
            len(studies),
            total_fetched,
        )

        if not next_token:
            break
        if sleep_seconds > 0:
            time.sleep(sleep_seconds)

    return {
        "condition": condition,
        "pages": page_num,
        "studies_fetched": total_fetched,
        "output_dir": str(out_dir),
    }


def run_fetch(
    data_dir: Path,
    conditions: list[str],
    ingestion_date: str,
    max_per_condition: int = 700,
    updated_since: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch Bronze JSON pages for all requested conditions."""
    bronze_dir = data_dir / "bronze"
    results = []
    with requests.Session() as session:
        session.headers.update({"User-Agent": "TrialMatch-UBI-EC27-01/1.0 (Educational Project)"})
        for condition in conditions:
            stats = fetch_condition_pages(
                condition=condition,
                bronze_dir=bronze_dir,
                ingestion_date=ingestion_date,
                max_studies=max_per_condition,
                session=session,
                updated_since=updated_since,
            )
            results.append(stats)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch ClinicalTrials.gov v2 studies into Bronze.")
    parser.add_argument("--data-dir", type=Path, default=Path("pipelines/data"))
    parser.add_argument(
        "--date", default=date.today().isoformat(), help="Ingestion date YYYY-MM-DD"
    )
    parser.add_argument(
        "--conditions",
        default=",".join(DEFAULT_CONDITIONS),
        help="Comma-separated condition names",
    )
    parser.add_argument("--max-per-condition", type=int, default=700)
    parser.add_argument(
        "--updated-since",
        default=None,
        help="Optional ISO date YYYY-MM-DD to fetch only studies updated on or after this date",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]
    summary = run_fetch(
        args.data_dir,
        conditions,
        args.date,
        args.max_per_condition,
        updated_since=args.updated_since,
    )
    total = sum(item["studies_fetched"] for item in summary)
    logger.info(
        "Bronze fetch complete: %d raw study records across %d conditions.", total, len(conditions)
    )


if __name__ == "__main__":
    main()
