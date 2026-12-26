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

RUN sed -i 's/\r$//' backend/entrypoint.sh && chmod +x backend/entrypoint.sh

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["./backend/entrypoint.sh"]
