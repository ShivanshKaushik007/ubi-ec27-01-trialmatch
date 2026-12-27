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
import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.embeddings import cosine_similarity, embed_query
from ai.llm import LLMClientError, generate_text
from backend.app.models.entities import CriteriaChunk

logger = logging.getLogger(__name__)

ABSTENTION_TEXT = "Not found in the available sources."

RAG_SYSTEM_PROMPT = (
    "You are TrialMatch, a clinical trial eligibility research assistant. "
    "Answer the user's question using ONLY the provided clinical trial context snippets. "
    "Cite every claim using the exact format [NCT######## | section]. "
    "If the provided context does NOT contain enough information to answer the question, "
    "respond with EXACTLY: 'Not found in the available sources.' "
    "Never invent NCT numbers, doses, age limits, or eligibility rules."
)


def retrieve_chunks(
    db: Session,
    *,
    query: str,
    nct_id: str | None = None,
    condition: str | None = None,
    phase: str | None = None,
    min_age: float | None = None,
    top_k: int = 6,
    embed_fn=embed_query,
) -> list[dict[str, Any]]:
    """Retrieve top-k chunks filtered by metadata, sorted by cosine similarity."""
    query_vec = embed_fn(query)
    dialect = db.bind.dialect.name if db.bind is not None else ""

    stmt = select(CriteriaChunk)
    if nct_id:
        stmt = stmt.where(CriteriaChunk.nct_id == nct_id.strip().upper())
    if condition:
        stmt = stmt.where(CriteriaChunk.primary_condition.ilike(f"%{condition.strip()}%"))
    if phase:
        stmt = stmt.where(CriteriaChunk.primary_phase.ilike(f"%{phase.strip()}%"))
    if min_age is not None:
        # Keep trials whose maximum age allows a patient aged `min_age` (or has no upper cap)
        stmt = stmt.where(
            (CriteriaChunk.max_age_years.is_(None)) | (CriteriaChunk.max_age_years >= min_age)
        )

    if dialect == "postgresql":
        from pgvector.sqlalchemy import Vector
        from sqlalchemy import cast

        dim = int(os.getenv("EMBEDDING_DIM", "384"))
        distance_expr = cast(CriteriaChunk.embedding, Vector(dim)).cosine_distance(query_vec)
        rows = db.execute(
            select(CriteriaChunk, (1.0 - distance_expr).label("similarity"))
            .where(*stmt._where_criteria)
            .order_by(distance_expr.asc())
            .limit(top_k)
        ).all()
        return [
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

    # SQLite / non-pgvector fallback for fast automated unit tests
    candidates = db.execute(stmt).scalars().all()
    scored = []
    for ch in candidates:
        sim = cosine_similarity(query_vec, list(ch.embedding or []))
        scored.append(
            {
                "nct_id": ch.nct_id,
                "section": ch.section,
                "criterion_type": ch.criterion_type,
                "chunk_index": ch.chunk_index,
                "score": round(sim, 4),
                "snippet": ch.chunk_text,
            }
        )
    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:top_k]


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
    k = top_k if top_k is not None else int(os.getenv("RAG_TOP_K", "10"))
    threshold = (
        min_similarity
        if min_similarity is not None
        else float(os.getenv("RAG_MIN_SIMILARITY", "0.25"))
    )

    chunks = retrieve_chunks(
        db,
        query=question,
        nct_id=nct_id,
        condition=condition,
        phase=phase,
        min_age=min_age,
        top_k=k,
        embed_fn=embed_fn,
    )
    retrieval_ms = round((time.perf_counter() - started) * 1000, 2)

    # Guard 1: decline immediately when nothing passes the similarity threshold
    relevant = [ch for ch in chunks if ch["score"] >= threshold]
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
    user_prompt = (
        f"Question: {question}\n\n"
        f"Retrieved Context:\n{context_block}\n\n"
        "Answer clearly, concisely, and cite every fact as [NCT######## | section]. "
        f"If the context does not answer the question, respond with: '{ABSTENTION_TEXT}'"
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
    abstained = ans_low.startswith("not found in the available sources") or (
        "not found in the available sources" in ans_low and not has_nct_cite
    )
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
