# Backend image: pipeline + worker. Runs once and exits (Cloud Run Job).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY policy ./policy
COPY contract ./contract
COPY sources ./sources
RUN pip install --no-cache-dir ".[gcs]" && useradd -r -u 10001 app
USER app
# policy/ and contract/ are read relative to the source tree
ENV PYTHONPATH=/app/src
ENTRYPOINT ["python", "-m", "scorecard.worker.runner"]
