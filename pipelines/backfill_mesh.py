"""Idempotent MeSH backfill for existing `trials` rows after migration 0003 (FR-S01).

Populates `mesh_terms`, `mesh_ancestors`, and `mesh_ids` on already-ingested trials
from their stored `conditions` / `primary_condition` columns (no API re-fetch needed).

Usage:
    python -m pipelines.backfill_mesh
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from pipelines.mesh import map_study_conditions_to_mesh

logger = logging.getLogger(__name__)


def _parse_json_list(val: Any) -> list[Any]:
    if isinstance(val, list):
        return val
    if isinstance(val, str) and val.strip():
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []


def backfill_mesh_columns(
    engine: Engine,
    *,
    only_empty: bool = True,
) -> dict[str, int]:
    """Compute and persist MeSH annotations for existing trials rows idempotently."""
    checked = 0
    updated = 0
    unmapped = 0
    is_pg = engine.dialect.name == "postgresql"

    update_sql = text(
        """
        UPDATE trials
        SET mesh_terms = CAST(:mesh_terms AS jsonb),
            mesh_ancestors = CAST(:mesh_ancestors AS jsonb),
            mesh_ids = CAST(:mesh_ids AS jsonb)
        WHERE nct_id = :nct_id
        """
        if is_pg
        else """
        UPDATE trials
        SET mesh_terms = :mesh_terms,
            mesh_ancestors = :mesh_ancestors,
            mesh_ids = :mesh_ids
        WHERE nct_id = :nct_id
        """
    )

    with engine.begin() as conn:
        rows = conn.execute(
            text("SELECT nct_id, conditions, primary_condition, mesh_ids FROM trials")
        ).fetchall()

        updates: list[dict[str, str]] = []
        for nct_id, conditions, primary_condition, existing_mesh_ids in rows:
            checked += 1
            current_ids = _parse_json_list(existing_mesh_ids)
            if only_empty and current_ids:
                continue

            cond_list = [c.strip() for c in str(conditions or "").split("|") if c.strip()]
            mapped = map_study_conditions_to_mesh(
                {},
                conditions_list=cond_list,
                primary_condition=str(primary_condition or ""),
            )
            if not mapped["mesh_ids"]:
                unmapped += 1
                continue
            if sorted(str(x) for x in current_ids) == mapped["mesh_ids"]:
                continue

            updates.append(
                {
                    "nct_id": str(nct_id),
                    "mesh_terms": json.dumps(mapped["mesh_terms"], ensure_ascii=False),
                    "mesh_ancestors": json.dumps(mapped["mesh_ancestors"], ensure_ascii=False),
                    "mesh_ids": json.dumps(mapped["mesh_ids"], ensure_ascii=False),
                }
            )

        if updates:
            conn.execute(update_sql, updates)
            updated = len(updates)

    summary = {"checked": checked, "updated": updated, "unmapped": unmapped}
    logger.info("MeSH backfill complete: %s", summary)
    return summary


def main() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL must be set to backfill MeSH terms.")
    engine = create_engine(db_url, pool_pre_ping=True)
    result = backfill_mesh_columns(engine, only_empty=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
