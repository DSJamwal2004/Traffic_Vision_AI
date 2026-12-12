"""
app/routers/health.py

Production health, liveness, and readiness endpoints.

Endpoints:
    GET /api/v1/health       - General system status and metadata (backwards-compatible)
    GET /api/v1/health/live  - Process liveness check for orchestrators / container runtime
    GET /api/v1/health/ready - Readiness check verifying database connectivity
"""
from datetime import UTC, datetime
import logging

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "",
    summary="Health check",
    description="Returns service status and uptime metadata. No authentication required.",
    response_description="Service health status",
)
async def health_check() -> dict:
    """Return backwards-compatible system status metadata."""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "timestamp": datetime.now(UTC).isoformat(),
        # Lets the UI name the data source and judge staleness against the
        # real polling interval (15 s simulated vs ~300 s from a traffic API).
        "traffic_feed": {
            "enabled": settings.traffic_ingestion_enabled,
            "source": settings.traffic_provider,
            "interval_seconds": settings.traffic_simulation_interval_seconds,
        },
    }


@router.get(
    "/live",
    summary="Liveness check",
    description="Indicates whether the application process is alive. Used by Kubernetes/Docker liveness probes.",
    response_description="Process liveness state",
)
async def liveness_check() -> dict:
    """Return immediate process liveness confirmation."""
    return {
        "status": "alive",
        "timestamp": datetime.now(UTC).isoformat(),
    }


@router.get(
    "/ready",
    summary="Readiness check",
    description="Verifies that the backend can serve requests by checking database connectivity. Returns 503 if database is unreachable.",
    response_description="Service readiness state",
)
async def readiness_check(
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    """
    Verify application readiness by executing a lightweight database query.
    Returns HTTP 200 on success, HTTP 503 on database connectivity failure.
    Does not expose sensitive credentials or database connection details.
    """
    from app.ml.model_registry import ModelRegistry  # noqa: PLC0415

    models = ModelRegistry.status()
    models_ok = models["loaded"] or not settings.ml_models_are_required
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Readiness check failed: database connectivity issue: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "unready",
                "database": "disconnected",
                "service": settings.app_name,
                "timestamp": datetime.now(UTC).isoformat(),
            },
        )
    try:
        ingestion = await _ingestion_status(db)
    except Exception as exc:  # noqa: BLE001 - informational only, never affects readiness
        logger.warning("Readiness: ingestion status unavailable: %s", exc)
        ingestion = {"enabled": settings.traffic_ingestion_enabled, "owner_active": None}
    return JSONResponse(
        # AUDIT-030: required-but-missing models make the instance unready.
        status_code=status.HTTP_200_OK if models_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "ready" if models_ok else "unready",
            "database": "connected",
            "models": {k: v for k, v in models.items() if k != "error"},
            "ingestion": ingestion,
            "service": settings.app_name,
            "timestamp": datetime.now(UTC).isoformat(),
        },
    )


async def _ingestion_status(db: AsyncSession) -> dict:
    """
    Informational ingestion status for operators (AUDIT-009): whether ingestion
    is enabled and whether some process currently holds an unexpired lease.
    Does not affect readiness (another instance or the dedicated worker may be
    the owner) and does not reveal owner identities.
    """
    if not settings.traffic_ingestion_enabled:
        return {"enabled": False}
    from app.repositories.job_lease_repository import JobLeaseRepository  # noqa: PLC0415
    from app.services.ingestion_runner import INGESTION_JOB_NAME  # noqa: PLC0415

    lease = await JobLeaseRepository(db).get(INGESTION_JOB_NAME)
    expires = lease.expires_at if lease is not None else None
    if expires is not None and expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    active = bool(lease and lease.owner_id and expires and expires > datetime.now(UTC))
    return {"enabled": True, "owner_active": active}
