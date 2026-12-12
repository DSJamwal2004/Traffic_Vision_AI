# ─── Stage 1: Base Image ──────────────────────────────────────────────────────
FROM python:3.12-slim

# Prevent Python from writing .pyc files and buffer stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8000 \
    ML_ARTIFACTS_DIR=/app/ml/artifacts

WORKDIR /app

# Install minimal OS runtime dependencies (curl for container healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY backend/requirements.txt requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy backend application source, migrations, and configuration
COPY backend/app/ app/
COPY backend/alembic/ alembic/
COPY backend/alembic.ini .
COPY backend/pyproject.toml .
COPY backend/entrypoint.sh .
# Operational scripts (e.g. scripts/create_admin.py for the first-admin bootstrap)
COPY backend/scripts/ scripts/

# Copy production ML model artifacts and metadata cards
COPY ml/artifacts/ /app/ml/artifacts/

# Create non-root user and set permissions
# (sed: a checkout on Windows can give the script CRLF line endings, and
# "#!/bin/sh\r" makes the container fail with "no such file or directory")
RUN useradd -m -u 1001 appuser && \
    sed -i 's/\r$//' entrypoint.sh && \
    chmod +x entrypoint.sh && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# Container healthcheck using liveness endpoint
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f "http://localhost:${PORT}/api/v1/health/live" || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
