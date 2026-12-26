"""Document chunking strategy for ClinicalTrials.gov RAG corpus (Section 6.5).

Chunking strategy (documented & justified for Runbook Section 10):
1. Eligibility criteria -> CHUNKED BY CRITERION BULLET (one atomic rule per chunk).
   Why? Mixing 15 inclusion/exclusion bullets into one big chunk blurs vector similarity
   and makes citations vague. One bullet = sharp retrieval + exact NCT/section citation.
2. Brief summary -> kept as a single chunk (split with 350-word window + 50-word overlap
   only if unusually long).
3. Arms & interventions -> kept per line/entry (split with same window only if > 350 words).
"""

from __future__ import annotations

import hashlib
from typing import Any

MAX_WORDS_PER_CHUNK = 350
OVERLAP_WORDS = 50


def content_hash(text: str) -> str:
    """SHA-256 hash so re-ingestion skips unchanged chunks idempotently."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def split_long_text(
    text: str,
    max_words: int = MAX_WORDS_PER_CHUNK,
    overlap_words: int = OVERLAP_WORDS,
) -> list[str]:
    """Split long prose into overlapping word windows without dropping sentences abruptly."""
    words = text.split()
    if len(words) <= max_words:
        return [text.strip()] if text.strip() else []

    chunks: list[str] = []
    step = max(1, max_words - overlap_words)
    for start in range(0, len(words), step):
        window = words[start : start + max_words]
        if window:
            chunks.append(" ".join(window))
        if start + max_words >= len(words):
            break
    return chunks


def build_chunks_for_trial(
    *,
    nct_id: str,
    primary_condition: str,
    primary_phase: str,
    min_age_years: float | None,
    max_age_years: float | None,
    sex: str,
    brief_summary: str | None,
    arms_interventions_text: str | None,
    criteria_bullets: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Convert one trial's structured text fields into metadata-rich RAG chunks."""
    common_meta = {
        "nct_id": nct_id,
        "primary_condition": primary_condition,
        "primary_phase": primary_phase,
        "min_age_years": min_age_years,
        "max_age_years": max_age_years,
        "sex": sex,
    }
    chunks: list[dict[str, Any]] = []

    # 1) Eligibility criteria — one chunk per criterion bullet (tagged inclusion/exclusion)
    for item in criteria_bullets:
        c_type = str(item.get("criterion_type", "general")).lower()
        c_text = str(item.get("criterion_text", "")).strip()
        c_idx = int(item.get("criterion_index", len(chunks) + 1))
        if not c_text:
            continue
        section = c_type if c_type in {"inclusion", "exclusion"} else "eligibility"
        enriched_text = f"[{nct_id} | {section} criterion #{c_idx} | {primary_condition} | {primary_phase}] {c_text}"
        chunks.append(
            {
                **common_meta,
                "section": section,
                "criterion_type": c_type,
                "chunk_index": c_idx,
                "chunk_text": enriched_text,
                "content_hash": content_hash(enriched_text),
            }
        )

    # 2) Brief summary chunks
    if brief_summary and brief_summary.strip():
        for idx, piece in enumerate(split_long_text(brief_summary.strip()), start=1):
            enriched_text = (
                f"[{nct_id} | brief_summary | {primary_condition} | {primary_phase}] {piece}"
            )
            chunks.append(
                {
                    **common_meta,
                    "section": "brief_summary",
                    "criterion_type": None,
                    "chunk_index": idx,
                    "chunk_text": enriched_text,
                    "content_hash": content_hash(enriched_text),
                }
            )

    # 3) Arms & interventions chunks
    if arms_interventions_text and arms_interventions_text.strip():
        counter = 0
        for line in arms_interventions_text.splitlines():
            clean_line = line.strip()
            if not clean_line:
                continue
            for piece in split_long_text(clean_line):
                counter += 1
                enriched_text = f"[{nct_id} | arms_interventions | {primary_condition} | {primary_phase}] {piece}"
                chunks.append(
                    {
                        **common_meta,
                        "section": "arms_interventions",
                        "criterion_type": None,
                        "chunk_index": counter,
                        "chunk_text": enriched_text,
                        "content_hash": content_hash(enriched_text),
                    }
                )

    return chunks
