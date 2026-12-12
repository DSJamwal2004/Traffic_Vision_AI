"""
app/dependencies/routes.py

Dependency injection factory for the Routes module.

Constructs RouteService with its required repositories:
  - RouteRepository      (primary entity access)
  - SegmentRepository    (segment existence validation)
  - ReadingRepository    (latest readings for /traffic and /estimate)
  - PredictionRepository (optional: for predicted congestion in /compare)

Follows the exact factory pattern used by all existing modules.
"""
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.maps_adapter import OSRMAdapter
from app.core.config import settings
from app.core.database import get_db
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.reading_repository import ReadingRepository
from app.repositories.route_repository import RouteRepository
from app.repositories.segment_repository import SegmentRepository
from app.services.route_service import RouteService


async def get_route_service(db: AsyncSession = Depends(get_db)) -> RouteService:
    """DI factory: constructs and returns a fully wired RouteService."""
    maps = (
        OSRMAdapter(base_url=settings.maps_provider_url, api_key=settings.maps_api_key or None)
        if settings.maps_routing_enabled
        else None
    )
    return RouteService(
        RouteRepository(db),
        SegmentRepository(db),
        ReadingRepository(db),
        PredictionRepository(db),
        maps_adapter=maps,
    )
