FROM python:3.11-slim

WORKDIR /app

# Install pipeline dependencies
COPY pipelines/requirements.txt ./pipelines/requirements.txt
RUN pip install --no-cache-dir -r pipelines/requirements.txt

# Copy pipeline code and small committed sample data
COPY pipelines ./pipelines

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

CMD ["python", "pipelines/run_pipeline.py", "--all"]
