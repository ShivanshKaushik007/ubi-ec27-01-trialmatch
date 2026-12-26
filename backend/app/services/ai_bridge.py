"""Bridge layer connecting FastAPI routers to Step 5's `ai/` RAG & Agent modules.

If the full `ai/` package (sentence-transformers / Ollama / LangGraph) is not yet installed
or Ollama is offline during lightweight API unit tests, callers receive a clear, explicit
503 or deterministic fallback message instead of crashing with an import error.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from backend.app.models.entities import Patient, Trial

logger = logging.getLogger(__name__)


def answer_rag_question(
    db: Session,
    *,
    question: str,
    nct_id: str | None = None,
    condition: str | None = None,
    phase: str | None = None,
    min_age: float | None = None,
    top_k: int | None = None,
) -> dict[str, Any]:
    """Delegate RAG question answering to `ai.rag.answer_question` (built in Step 5)."""
    from ai.rag import answer_question

    return answer_question(
        db=db,
        question=question,
        nct_id=nct_id,
        condition=condition,
        phase=phase,
        min_age=min_age,
        top_k=top_k,
    )


def run_prescreening_agent(
    db: Session,
    *,
    patient: Patient,
    trial: Trial,
) -> dict[str, Any]:
    """Delegate pre-screening execution to `ai.agent.run_agent` (built in Step 5)."""
    from ai.agent import run_agent

    return run_agent(db=db, patient=patient, trial=trial)
