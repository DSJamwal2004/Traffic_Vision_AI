"""
app/main.py

FastAPI application factory for TrafficVision AI.

Design decisions:
  - Uses lifespan context manager (modern FastAPI pattern, replaces on_event).
  - All routers registered under /api/v1 prefix.
  - Exception handlers and middleware registered centrally.
  - Health endpoints live in app/routers/health.py.

Extension point for Backend Developer #2:
    Register your routers in `app/routers/__init__.py`.
    You do not need to modify this file.
"""
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import asyncio

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.core.middleware import register_middleware
from app.core.database import AsyncSessionLocal

from app.services.ingestion_runner import IngestionRunner, stop_runner_task
from app.services.provider_factory import provider_factory_from_settings

# Import all models so SQLAlchemy metadata is populated for Alembic
import app.models  # noqa: F401

logger = get_logger(__name__)

_ingestion_task: asyncio.Task | None = None
_ingestion_cancel_event = asyncio.Event()


def build_ingestion_runner() -> IngestionRunner:
    """Lease-guarded simulation runner shared by web workers and the dedicated worker."""
    return IngestionRunner(
        AsyncSessionLocal,
        interval_seconds=settings.traffic_simulation_interval_seconds,
        lease_ttl_seconds=settings.ingestion_lease_ttl_seconds,
        provider_factory=provider_factory_from_settings(),
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager.

    Startup: Initialize logging, log startup info.
    Shutdown: Log clean shutdown.

    Note: Database connections are managed per-request via get_db().
    Connection pool is created lazily on first use.
    """
    # ── Startup ──────────────────────────────────────────────────────────────
    setup_logging()
    logger.info(
        "Starting %s v%s | env=%s | debug=%s | api_docs=%s",
        settings.app_name,
        settings.app_version,
        settings.app_env,
        settings.debug,
        settings.docs_enabled,
    )
    # ── Preload ML Models ───────────────────────────────────────────────────
    try:
        from app.ml.model_registry import ModelRegistry
        registry = ModelRegistry.get_instance()
        logger.info(
            "ML models preloaded: %d speed/volume models active.",
            len(registry.speed_models) + len(registry.volume_models),
        )
    except Exception as exc:
        if settings.ml_models_are_required:
            # AUDIT-030: fail fast instead of serving 500s on every forecast.
            logger.critical("ML models failed to load and are required: %s", exc)
            raise
        logger.warning("ML model preloading failed (forecasts unavailable): %s", exc)

    global _ingestion_task
    if settings.traffic_ingestion_enabled and settings.traffic_ingestion_embedded:
        # Every web worker may start a runner; the database lease guarantees that
        # only one of them (cluster-wide) actually ingests (AUDIT-009).
        _ingestion_cancel_event.clear()
        _ingestion_task = asyncio.create_task(build_ingestion_runner().run(_ingestion_cancel_event))
        logger.info("Traffic ingestion enabled (embedded, lease-guarded runner started).")
    elif settings.traffic_ingestion_enabled:
        logger.info("Traffic ingestion enabled but not embedded; expecting a dedicated ingestion worker.")

    yield

    # ── Shutdown ─────────────────────────────────────────────────────────────
    logger.info("Shutting down %s", settings.app_name)
    if _ingestion_task:
        await stop_runner_task(_ingestion_task, _ingestion_cancel_event)
        _ingestion_task = None


def create_application() -> FastAPI:
    """
    Application factory — creates and configures the FastAPI instance.

    Returns a fully configured FastAPI application with:
      - CORS, request ID, and request logging middleware
      - Versioned API routes (/api/v1/...)
      - Centralized exception handlers
      - Custom OpenAPI documentation
    """
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "TrafficVision AI — Backend API\n\n"
            "API for the TrafficVision AI smart traffic prediction and congestion management "
            "system: traffic segments, readings, alerts, incidents, notifications, forecasts, "
            "routes, analytics, and authentication/user management.\n\n"
            "## Authentication\n\n"
            "Use `POST /api/v1/auth/register` to create an account, "
            "then `POST /api/v1/auth/login` to receive a Bearer JWT. "
            "Include it as `Authorization: Bearer <token>` on protected endpoints.\n\n"
            "Click the **Authorize** button 🔒 above to enter your token."
        ),
        # Interactive docs and the schema are disabled in production unless
        # API_DOCS_ENABLED=true is set explicitly (AUDIT-015).
        openapi_url=f"{settings.api_v1_prefix}/openapi.json" if settings.docs_enabled else None,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        lifespan=lifespan,
        contact={
            "name": "TrafficVision AI Backend Team",
            "email": "backend@trafficvision.ai",
        },
        license_info={"name": "MIT"},
    )

    # ── Middleware ────────────────────────────────────────────────────────────
    register_middleware(app)

    # ── Exception Handlers ───────────────────────────────────────────────────
    register_exception_handlers(app)

    # ── API Routers ──────────────────────────────────────────────────────────
    from app.routers import get_api_router
    
    app.include_router(get_api_router(), prefix=settings.api_v1_prefix)

    return app


# ── Application singleton ─────────────────────────────────────────────────────
app = create_application()
