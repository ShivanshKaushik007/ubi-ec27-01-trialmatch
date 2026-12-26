#!/bin/sh
set -e

echo "[backend] Applying Alembic database migrations..."
alembic -c backend/alembic.ini upgrade head

echo "[backend] Seeding demo users and synthetic patients (idempotent)..."
python -m backend.app.seed

echo "[backend] Starting FastAPI server..."
exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
