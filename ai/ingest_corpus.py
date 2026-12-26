"""Idempotent corpus ingestion: chunks trials, computes local embeddings, upserts into pgvector.

Usage:
    python -m ai.ingest_corpus
    python -m ai.ingest_corpus --limit 50 --batch-size 64
"""

from __future__ import annotations

import argparse
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ai.chunking import build_chunks_for_trial
from ai.embeddings import embed_texts
from backend.app.core.database import SessionLocal
from backend.app.models.entities import CriteriaChunk, Trial

logger = logging.getLogger(__name__)


def ingest_trial_corpus(
    db: Session,
    *,
    limit: int | None = None,
    batch_size: int = 64,
    embed_fn=embed_texts,
) -> dict[str, int]:
    """Chunk trials into criteria_chunks and skip unchanged chunks using content_hash."""
    stmt = select(Trial).options(selectinload(Trial.criteria)).order_by(Trial.nct_id)
    if limit is not None:
        stmt = stmt.limit(limit)
    trials = db.execute(stmt).scalars().all()

    pending_chunks: list[dict] = []
    skipped = 0

    for trial in trials:
        bullets = [
            {
                "criterion_type": c.criterion_type,
                "criterion_index": c.criterion_index,
                "criterion_text": c.criterion_text,
            }
            for c in sorted(trial.criteria, key=lambda x: x.criterion_index)
        ]
        chunks = build_chunks_for_trial(
            nct_id=trial.nct_id,
            primary_condition=trial.primary_condition,
            primary_phase=trial.primary_phase,
            min_age_years=trial.min_age_years,
            max_age_years=trial.max_age_years,
            sex=trial.sex,
            brief_summary=trial.brief_summary,
            arms_interventions_text=trial.arms_interventions_text,
            criteria_bullets=bullets,
        )

        # Load existing chunks for this trial once for idempotent hash diffing
        existing_map = {
            (row.section, row.chunk_index): row
            for row in db.execute(
                select(CriteriaChunk).where(CriteriaChunk.nct_id == trial.nct_id)
            ).scalars()
        }

        for ch in chunks:
            key = (ch["section"], ch["chunk_index"])
            existing = existing_map.get(key)
            if existing is not None and existing.content_hash == ch["content_hash"]:
                skipped += 1
                continue
            pending_chunks.append({**ch, "_existing": existing})

    upserted = 0
    for start in range(0, len(pending_chunks), batch_size):
        batch = pending_chunks[start : start + batch_size]
        vectors = embed_fn([item["chunk_text"] for item in batch])
        for item, vec in zip(batch, vectors, strict=True):
            existing = item.pop("_existing")
            if existing is not None:
                for field in [
                    "criterion_type",
                    "primary_condition",
                    "primary_phase",
                    "min_age_years",
                    "max_age_years",
                    "sex",
                    "chunk_text",
                    "content_hash",
                ]:
                    setattr(existing, field, item[field])
                existing.embedding = vec
            else:
                db.add(CriteriaChunk(**item, embedding=vec))
            upserted += 1
        db.commit()
        logger.info(
            "Indexed batch %d/%d (%d total upserted)",
            start + len(batch),
            len(pending_chunks),
            upserted,
        )

    return {"trials_scanned": len(trials), "chunks_upserted": upserted, "chunks_skipped": skipped}


def main() -> None:
    parser = argparse.ArgumentParser(description="Chunk & embed trial corpus into pgvector.")
    parser.add_argument(
        "--limit", type=int, default=None, help="Optional max number of trials to index"
    )
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with SessionLocal() as db:
        stats = ingest_trial_corpus(db, limit=args.limit, batch_size=args.batch_size)
    logger.info("Corpus ingestion complete: %s", stats)


if __name__ == "__main__":
    main()
