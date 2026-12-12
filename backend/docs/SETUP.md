# Setup & Deployment Guide — TrafficVision AI Backend

## Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | 3.12+ | Python 3.12.13 verified |
| PostgreSQL | 14+ | PostgreSQL 16 recommended (or Docker) |
| Docker | 20.10+ | Optional (for the container image) |
| Git | any | For version control |

---

## 1. Quickstart with Docker

```bash
# From the repository root (the image bakes in ml/artifacts and runs `alembic upgrade head` on start)
docker build -f backend/Dockerfile -t trafficvision-backend .
docker run --rm -p 8000:8000 \
  -e APP_ENV=development \
  -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@host.docker.internal:5432/trafficvision" \
  -e JWT_SECRET_KEY="dev-only-secret-change-me-0f3a9c7e1b5d4f2a8c6e0b9d7f1a3c5e" \
  trafficvision-backend
curl http://localhost:8000/api/v1/health/ready
```
The repository has no Docker Compose file; start PostgreSQL separately (locally or `docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=trafficvision postgres:16`).

---

## 2. Local Python Virtual Environment Setup

### A. Clone and Virtual Environment

```bash
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

### B. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements-dev.txt   # runtime + test tooling
```

### C. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` with your local values:

```env
# Application
APP_NAME="TrafficVision AI"
APP_VERSION="1.4.0"
APP_ENV="development"
DEBUG=true
LOG_LEVEL="DEBUG"

# API Prefix
API_V1_PREFIX="/api/v1"

# Database (PostgreSQL)
DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5432/trafficvision"

# JWT Secret & Expiration (Generate via: python -c "import secrets; print(secrets.token_hex(64))")
JWT_SECRET_KEY="your-very-secure-random-secret-min-32-chars"
JWT_ALGORITHM="HS256"
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30

# CORS
ALLOWED_ORIGINS="http://localhost:3000,http://localhost:5173"

# Maps Provider (Optional)
MAPS_PROVIDER_URL="http://router.project-osrm.org"
MAPS_API_KEY=""

# Operational Intelligence
TREND_INCREASING_THRESHOLD_PERCENT=5.0
TREND_DECREASING_THRESHOLD_PERCENT=-5.0
```

---

## 3. Database Setup & Migrations

### Apply Migrations

Run all database migrations up to the current head (`0016`):

```bash
alembic upgrade head
```

### Verify Migration History

```bash
alembic current    # Shows: 0016 (head)
alembic history    # Shows full chain: 0001 -> 0008 -> 3b8c7d3f099c -> 0009 -> ... -> 0016
```

---

## 4. Run Development Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive API documentation will be available at:
- Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
- ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## 5. Health & Liveness Verification

The backend exposes three production health probes:

### 1. General Health Probe
```bash
curl http://localhost:8000/api/v1/health
```
```json
{
  "status": "healthy",
  "service": "TrafficVision AI",
  "version": "1.4.0",
  "environment": "development",
  "timestamp": "2026-08-26T19:00:00+00:00"
}
```

### 2. Process Liveness Probe (Kubernetes / Docker)
```bash
curl http://localhost:8000/api/v1/health/live
```
```json
{
  "status": "alive",
  "timestamp": "2026-11-30T10:00:00+00:00"
}
```

### 3. Database Readiness Probe (Kubernetes / Load Balancer)
```bash
curl http://localhost:8000/api/v1/health/ready
```
- Returns `200 OK` when the database is reachable and (if required) the ML models are loaded; `503` otherwise. The body also reports model status (`models`), see `docs/API_REFERENCE.md`:
  ```json
  {
    "status": "ready",
    "database": "connected"
  }
  ```
- Returns `503 Service Unavailable` if the database is unreachable or down.

---

## 6. Running Tests & Quality Assurance

### Execute Pytest Suite

```bash
# Run full suite
pytest -v

# Run with durations
pytest -v --durations=10

# Run specific domain module
pytest tests/test_routes/ -v
pytest tests/test_health/ -v
pytest tests/test_optimizations/ -v
```

### Test Suite Verification Summary
- About 660 backend tests. With the default SQLite database the PostgreSQL-only `date_trunc` tests are skipped.
- CI (`.github/workflows/backend-ci.yml`) runs migrations up/down/up and the full suite on PostgreSQL 16 via `TEST_DATABASE_URL`.

---

## 7. Production Hardening Checklist

- [x] **Non-root container user**: `Dockerfile` runs as `appuser` (uid 1001).
- [x] **Defensive container startup**: `entrypoint.sh` halts if migration fails.
- [x] **Idempotent notification delivery**: Database unique constraint `uq_notifications_recipient_event` (one notification per recipient per alert event).
- [x] **Batch route querying**: N+1 queries eliminated (81.8% query reduction).
- [x] **Production Health Probes**: `/health/live` and `/health/ready` implemented.
- [x] **Zero-secret repository**: `.env` ignored, `.env.example` provides documentation templates.
- [x] **Automated CI Workflow**: GitHub Actions pipeline validates syntax, migrations, tests, and Docker builds.
