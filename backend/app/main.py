"""
app/main.py

FastAPI application factory for TrafficVision AI.

Design decisions:
  - Uses lifespan context manager (modern FastAPI pattern, replaces on_event).
  - All routers registered under /api/v1 prefix.
  - Exception handlers and middleware registered centrally.
  - The health endpoint lives here (not in a router) to keep it dependency-free.

Extension point for Backend Developer #2:
    Register your routers in `app/routers/__init__.py`.
    You do not need to modify this file.
"""
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import asyncio
import traceback

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.core.middleware import register_middleware
from app.core.database import AsyncSessionLocal

from app.services.traffic_provider import SimulatedTrafficProvider
from app.services.ingestion_service import TrafficIngestionService

# Import all models so SQLAlchemy metadata is populated for Alembic
import app.models  # noqa: F401

logger = get_logger(__name__)

_ingestion_task: asyncio.Task | None = None
_ingestion_cancel_event = asyncio.Event()

async def run_ingestion_loop() -> None:
    """Background task to continually ingest simulated traffic."""
    logger.info("Traffic ingestion loop starting...")
    provider = None
    
    while not _ingestion_cancel_event.is_set():
        try:
            async with AsyncSessionLocal() as session:
                if not provider:
                    provider = SimulatedTrafficProvider(session)
                
                ingestion_service = TrafficIngestionService(session)
                await ingestion_service.ingest_traffic_tick(provider)
                # logger.debug("Traffic tick completed")
                
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Error in traffic ingestion loop: %s", exc)
            logger.error(traceback.format_exc())
            
        # Wait before next tick, check for cancellation
        try:
            await asyncio.wait_for(
                _ingestion_cancel_event.wait(), 
                timeout=settings.traffic_simulation_interval_seconds
            )
        except asyncio.TimeoutError:
            pass # normal timeout -> loop again
            
    logger.info("Traffic ingestion loop stopped.")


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
        "Starting %s v%s | env=%s | debug=%s",
        settings.app_name,
        settings.app_version,
        settings.app_env,
        settings.debug,
    )
    # ── Preload ML Models ───────────────────────────────────────────────────
    try:
        from app.ml.model_registry import ModelRegistry
        registry = ModelRegistry.get_instance()
        logger.info("ML Models preloaded successfully: %d models active.", len(registry.speed_models) + len(registry.volume_models) + 1)
    except Exception as exc:
        logger.warning("ML Model preloading encountered an issue during startup: %s", exc)

    global _ingestion_task
    if settings.traffic_ingestion_enabled:
        _ingestion_cancel_event.clear()
        _ingestion_task = asyncio.create_task(run_ingestion_loop())
        logger.info("Traffic ingestion enabled and background task started.")

    yield

    # ── Shutdown ─────────────────────────────────────────────────────────────
    logger.info("Shutting down %s", settings.app_name)
    if _ingestion_task:
        _ingestion_cancel_event.set()
        await _ingestion_task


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
            "This API provides authentication and user management for the "
            "TrafficVision AI smart traffic prediction and congestion management system.\n\n"
            "## Authentication\n\n"
            "Use `POST /api/v1/auth/register` to create an account, "
            "then `POST /api/v1/auth/login` to receive a Bearer JWT. "
            "Include it as `Authorization: Bearer <token>` on protected endpoints.\n\n"
            "Click the **Authorize** button 🔒 above to enter your token."
        ),
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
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
