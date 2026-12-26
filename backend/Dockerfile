FROM python:3.11-slim

WORKDIR /app

# Install backend + AI dependencies
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy backend, AI, pipelines (for shared synthetic generator), and schema SQL
COPY backend ./backend
COPY ai ./ai
COPY pipelines ./pipelines
COPY infra ./infra

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
