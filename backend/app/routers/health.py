"""Health check endpoint (unauthenticated for Docker/Kubernetes probes)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.schemas.api import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
        code = status.HTTP_200_OK
    except Exception:
        db_status = "error"
        code = status.HTTP_503_SERVICE_UNAVAILABLE

    payload = HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        database=db_status,
        app_name=settings.app_name,
        environment=settings.app_env,
    )
    return JSONResponse(status_code=code, content=payload.model_dump())
