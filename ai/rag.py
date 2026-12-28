"""RAG Question Answering over clinical trial corpus (FR-M05, AC-05, AC-12).

Grounding & safety guarantees:
1. Metadata pre-filtering (nct_id, condition, phase, min_age) narrows search before ranking.
2. Similarity threshold (RAG_MIN_SIMILARITY) abstains immediately when nothing relevant matches.
3. System prompt strictly instructs the LLM to answer ONLY from retrieved context, cite
   every claim as `[NCT######## | section]`, and reply "Not found in the available sources."
   when evidence is missing.
4. Supports both PostgreSQL `pgvector` cosine distance (`<=>`) AND pure-Python cosine
   fallback for SQLite unit tests.
"""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai.embeddings import cosine_similarity, embed_query, embed_texts
from ai.ingest_corpus import ingest_single_trial
from ai.llm import LLMClientError, generate_text
from backend.app.models.entities import CriteriaChunk, Trial

logger = logging.getLogger(__name__)

ABSTENTION_TEXT = "Not found in the available sources."

RAG_SYSTEM_PROMPT = (
    "You are TrialMatch, a clinical trial research assistant. "
    "Answer the question concisely using ONLY the provided clinical trial context snippets. "
    "Cite every claim using [NCT######## | section]. "
    "If the context answers part of the question, state the supported answer with citations "
    "and briefly mention which requested detail is missing. "
    f"Only if none of the snippets contain relevant information to answer the question, reply with: {ABSTENTION_TEXT} "
    "Never invent NCT numbers, doses, age limits, financial compensation, or eligibility rules."
)

_HEADER_ONLY_RE = re.compile(
    r"^(?:(?:inclusion|exclusion)\s+criteria|patient\s+characteristics|"
    r"disease\s+characteristics|prior\s+concurrent\s+therapy|age|sex|gender)"
    r"\s*:?$",
    re.IGNORECASE,
)

_METADATA_QUERY_RE = re.compile(
    r"\b(?:age|ages|older|younger|child|children|adult|adults|pediatric|elderly|"
    r"sex|gender|male|males|female|females|men|women|phase|phases|status|recruiting|"
    r"title|summary|overview|about this trial|purpose|enroll|enrollment|volunteer|"
    r"volunteers|condition|conditions|restrict|restriction|restrictions)\b",
    re.IGNORECASE,
)

_CRITERIA_QUERY_RE = re.compile(
    r"\b(?:inclusion|exclusion|criteria|eligib\w*)\b",
    re.IGNORECASE,
)

_TRAILING_ABSTENTION_RE = re.compile(
    r"(?:\s*['\"]?not found in the available sources\.?['\"]?\s*)+$",
    re.IGNORECASE,
)


def _strip_chunk_prefix(chunk_text: str) -> str:
    return re.sub(r"^\[[^\]]+\]\s*", "", chunk_text or "").strip()


def _is_header_only_chunk(chunk_text: str) -> bool:
    body = _strip_chunk_prefix(chunk_text)
    if not body:
        return True
    if len(re.sub(r"[^a-zA-Z0-9]", "", body)) < 3:
        return True
    if _HEADER_ONLY_RE.match(body):
        return True
    return len(body) <= 35 and body.endswith(":")


def _build_trial_metadata_chunk(db: Session, nct_id: str) -> dict[str, Any] | None:
    """Build a grounded structured metadata snippet for an NCT-scoped query."""
    trial = db.get(Trial, nct_id)
    if trial is None:
        return None

    age_min = (
        trial.minimum_age_raw
        or (f"{trial.min_age_years:g} Years" if trial.min_age_years is not None else "Not specified")
    )
    age_max = (
        trial.maximum_age_raw
        or (f"{trial.max_age_years:g} Years" if trial.max_age_years is not None else "No upper limit")
    )
    parts = [
        f"Title: {trial.brief_title}",
        f"Condition: {trial.primary_condition}",
        f"Phase: {trial.phases or trial.primary_phase}",
        f"Status: {trial.overall_status}",
        f"Sex eligibility: {trial.sex}",
        f"Age eligibility: minimum {age_min}, maximum {age_max}",
    ]
    if trial.healthy_volunteers is not None:
        parts.append(f"Accepts healthy volunteers: {'Yes' if trial.healthy_volunteers else 'No'}")
    if trial.enrollment_count is not None:
        parts.append(f"Target enrollment: {trial.enrollment_count}")
    if trial.brief_summary and trial.brief_summary.strip():
        summary_text = " ".join(trial.brief_summary.split())
        if len(summary_text) > 600:
            summary_text = summary_text[:597].rstrip() + "..."
        parts.append(f"Summary: {summary_text}")

    snippet = (
        f"[{trial.nct_id} | trial_metadata | {trial.primary_condition} | {trial.primary_phase}] "
        + "; ".join(parts)
        + "."
    )
    return {
        "nct_id": trial.nct_id,
        "section": "trial_metadata",
        "criterion_type": None,
        "chunk_index": 0,
        "score": 1.0,
        "snippet": snippet,
    }


def _ensure_trial_chunks_indexed(db: Session, nct_id: str, embed_fn) -> None:
    """Lazily embed a trial on first NCT-scoped query if it is not yet in criteria_chunks."""
    existing_count = db.execute(
        select(func.count(CriteriaChunk.id)).where(CriteriaChunk.nct_id == nct_id)
    ).scalar_one()
    if existing_count > 0:
        return

    batch_embed = (
        embed_texts
        if embed_fn is embed_query
        else (lambda texts: [embed_fn(t) for t in texts])
    )
    try:
        added = ingest_single_trial(db, nct_id=nct_id, embed_fn=batch_embed)
        if added:
            logger.info("Lazily indexed %d RAG chunks for %s", added, nct_id)
    except Exception as exc:
        db.rollback()
        logger.warning("Lazy chunk indexing failed for %s: %s", nct_id, exc)


def retrieve_chunks(
    db: Session,
    *,
    query: str,
    nct_id: str | None = None,
    condition: str | None = None,
    phase: str | None = None,
    min_age: float | None = None,
    top_k: int = 10,
    embed_fn=embed_query,
) -> list[dict[str, Any]]:
    """Retrieve top-k chunks filtered by metadata, sorted by cosine similarity."""
    clean_nct = nct_id.strip().upper() if nct_id else None
    if clean_nct:
        _ensure_trial_chunks_indexed(db, clean_nct, embed_fn)

    query_vec = embed_fn(query)
    dialect = db.bind.dialect.name if db.bind is not None else ""

    stmt = select(CriteriaChunk)
    if clean_nct:
        stmt = stmt.where(CriteriaChunk.nct_id == clean_nct)
    if condition:
        stmt = stmt.where(CriteriaChunk.primary_condition.ilike(f"%{condition.strip()}%"))
    if phase:
        stmt = stmt.where(CriteriaChunk.primary_phase.ilike(f"%{phase.strip()}%"))
    if min_age is not None:
        # Keep trials whose maximum age allows a patient aged `min_age` (or has no upper cap)
        stmt = stmt.where(
            (CriteriaChunk.max_age_years.is_(None)) | (CriteriaChunk.max_age_years >= min_age)
        )

    fetch_limit = top_k + 6 if clean_nct else top_k

    if dialect == "postgresql":
        from pgvector.sqlalchemy import Vector
        from sqlalchemy import cast

        dim = int(os.getenv("EMBEDDING_DIM", "384"))
        distance_expr = cast(CriteriaChunk.embedding, Vector(dim)).cosine_distance(query_vec)
        rows = db.execute(
            select(CriteriaChunk, (1.0 - distance_expr).label("similarity"))
            .where(*stmt._where_criteria)
            .order_by(distance_expr.asc())
            .limit(fetch_limit)
        ).all()
        results = [
            {
                "nct_id": ch.nct_id,
                "section": ch.section,
                "criterion_type": ch.criterion_type,
                "chunk_index": ch.chunk_index,
                "score": round(float(sim), 4),
                "snippet": ch.chunk_text,
            }
            for ch, sim in rows
        ]
    else:
        # SQLite / non-pgvector fallback for fast automated unit tests
        candidates = db.execute(stmt).scalars().all()
        results = []
        for ch in candidates:
            sim = cosine_similarity(query_vec, list(ch.embedding or []))
            results.append(
                {
                    "nct_id": ch.nct_id,
                    "section": ch.section,
                    "criterion_type": ch.criterion_type,
                    "chunk_index": ch.chunk_index,
                    "score": round(sim, 4),
                    "snippet": ch.chunk_text,
                }
            )
        results.sort(key=lambda item: item["score"], reverse=True)
        results = results[:fetch_limit]

    # Prefer substantive chunks over boilerplate section headings (e.g. "INCLUSION CRITERIA:")
    substantive = [r for r in results if not _is_header_only_chunk(r["snippet"])]
    final_list = substantive if substantive else results

    # For NCT-scoped criteria questions, keep inclusion/eligibility and exclusion balanced
    # so trials with many exclusion bullets don't drown out inclusion criteria.
    if clean_nct and _CRITERIA_QUERY_RE.search(query) and len(final_list) > 0:
        half = max(1, top_k // 2)
        inc_items = [r for r in final_list[:top_k] if r["section"] in {"inclusion", "eligibility"}]
        exc_items = [r for r in final_list[:top_k] if r["section"] == "exclusion"]
        if len(inc_items) < half or len(exc_items) < half:
            # Pull additional chunks from whichever section is under-represented
            missing_sections = (
                ["inclusion", "eligibility"]
                if len(inc_items) < len(exc_items)
                else ["exclusion"]
            )
            extra_rows = (
                db.execute(
                    select(CriteriaChunk)
                    .where(
                        CriteriaChunk.nct_id == clean_nct,
                        CriteriaChunk.section.in_(missing_sections),
                    )
                    .order_by(CriteriaChunk.chunk_index.asc())
                    .limit(20)
                )
                .scalars()
                .all()
            )
            extras = [
                {
                    "nct_id": ch.nct_id,
                    "section": ch.section,
                    "criterion_type": ch.criterion_type,
                    "chunk_index": ch.chunk_index,
                    "score": round(
                        float(
                            cosine_similarity(
                                query_vec,
                                [float(v) for v in ch.embedding]
                                if ch.embedding is not None
                                else [],
                            )
                        ),
                        4,
                    ),
                    "snippet": ch.chunk_text,
                }
                for ch in extra_rows
                if not _is_header_only_chunk(ch.chunk_text)
            ]
            if extras:
                extras.sort(key=lambda item: item["score"], reverse=True)
                seen = set()
                balanced: list[dict[str, Any]] = []
                for item in [*inc_items[:half], *exc_items[:half], *extras, *final_list]:
                    key = (item["nct_id"], item["section"], item["chunk_index"])
                    if key not in seen:
                        seen.add(key)
                        balanced.append(item)
                    if len(balanced) >= top_k:
                        break
                # Keep highest-similarity item first when ordering is similar
                balanced.sort(key=lambda item: item["score"], reverse=True)
                return balanced[:top_k]

    return final_list[:top_k]


def answer_question(
    db: Session,
    *,
    question: str,
    nct_id: str | None = None,
    condition: str | None = None,
    phase: str | None = None,
    min_age: float | None = None,
    top_k: int | None = None,
    min_similarity: float | None = None,
    embed_fn=embed_query,
    llm_fn=generate_text,
) -> dict[str, Any]:
    """Run metadata-filtered retrieval + grounded LLM generation with explicit citations."""
    started = time.perf_counter()
    clean_nct = nct_id.strip().upper() if nct_id else None
    k = top_k if top_k is not None else int(os.getenv("RAG_TOP_K", "10"))
    if clean_nct and top_k is None:
        k = max(k, 10)
    threshold = (
        min_similarity
        if min_similarity is not None
        else float(os.getenv("RAG_MIN_SIMILARITY", "0.25"))
    )

    chunks = retrieve_chunks(
        db,
        query=question,
        nct_id=clean_nct,
        condition=condition,
        phase=phase,
        min_age=min_age,
        top_k=k,
        embed_fn=embed_fn,
    )
    retrieval_ms = round((time.perf_counter() - started) * 1000, 2)

    relevant = [ch for ch in chunks if ch["score"] >= threshold]

    # For NCT-scoped queries, append structured trial metadata (age, sex, phase, status, title,
    # summary) after the highest-ranked retrieved chunks so protocol-level questions are grounded
    # without displacing the top semantic match from Source 1.
    if clean_nct and (relevant or _METADATA_QUERY_RE.search(question)):
        meta_chunk = _build_trial_metadata_chunk(db, clean_nct)
        if meta_chunk is not None:
            relevant = [*relevant, meta_chunk]

    # Guard 1: decline immediately when nothing passes the similarity threshold
    if not relevant:
        return {
            "question": question,
            "answer": ABSTENTION_TEXT,
            "abstained": True,
            "citations": [],
            "model_used": "abstention-threshold",
            "retrieval_time_ms": retrieval_ms,
        }

    context_block = "\n\n".join(
        f"Source {idx + 1} [{ch['nct_id']} | {ch['section']} #{ch['chunk_index']}]:\n{ch['snippet']}"
        for idx, ch in enumerate(relevant)
    )
    trial_header = f"Trial: {clean_nct}\n" if clean_nct else ""
    user_prompt = (
        f"{trial_header}Question: {question}\n\n"
        f"Context:\n{context_block}\n\n"
        "Summarize the relevant facts from the Context above using [NCT######## | section] citations."
    )

    try:
        answer_text, model_used = llm_fn(system_prompt=RAG_SYSTEM_PROMPT, user_prompt=user_prompt)
    except LLMClientError as exc:
        logger.warning(
            "LLM unavailable during RAG call; returning extractive snippet fallback: %s", exc
        )
        # Safe extractive fallback keeps citations verifiable when Ollama is offline
        top = relevant[0]
        answer_text = (
            f"Local LLM is currently offline. Closest matching trial evidence: "
            f"[{top['nct_id']} | {top['section']}] {top['snippet']}"
        )
        model_used = "extractive-fallback"

    ans_low = answer_text.strip().lower()
    has_nct_cite = "[nct" in ans_low
    abstained = (
        not ans_low
        or ans_low.startswith("not found in the available sources")
        or ("not found in the available sources" in ans_low and not has_nct_cite)
    )
    if not ans_low:
        answer_text = ABSTENTION_TEXT
    elif not abstained and has_nct_cite:
        answer_text = _TRAILING_ABSTENTION_RE.sub("", answer_text).strip()
    citations = (
        []
        if abstained
        else [
            {
                "nct_id": ch["nct_id"],
                "section": ch["section"],
                "chunk_index": ch["chunk_index"],
                "score": ch["score"],
                "snippet": ch["snippet"][:320],
            }
            for ch in relevant
        ]
    )

    return {
        "question": question,
        "answer": answer_text,
        "abstained": abstained,
        "citations": citations,
        "model_used": model_used,
        "retrieval_time_ms": retrieval_ms,
    }
