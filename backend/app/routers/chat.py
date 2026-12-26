"""RAG question-answering endpoint (FR-M05, AC-05, AC-12)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.entities import User
from backend.app.schemas.api import ChatRequest, ChatResponse
from backend.app.services.ai_bridge import answer_rag_question

router = APIRouter(tags=["RAG Chat"])


@router.post("/chat", response_model=ChatResponse)
def chat_rag(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ChatResponse:
    """Answer questions strictly from retrieved eligibility/summary/arms chunks with citations."""
    try:
        result = answer_rag_question(
            db=db,
            question=payload.question,
            nct_id=payload.nct_id,
            condition=payload.condition,
            phase=payload.phase,
            min_age=payload.min_age,
            top_k=payload.top_k,
        )
    except ModuleNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"RAG dependencies are not yet installed: {exc}",
        ) from exc

    return ChatResponse(**result)
