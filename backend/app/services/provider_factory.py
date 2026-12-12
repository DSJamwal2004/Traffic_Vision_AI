"""Choose the live traffic provider from settings (TRAFFIC_PROVIDER)."""
from __future__ import annotations

from collections.abc import Callable
from functools import partial

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings as default_settings
from app.core.logging import get_logger
from app.services.tomtom_provider import TomTomTrafficProvider
from app.services.traffic_provider import SimulatedTrafficProvider, TrafficProvider

logger = get_logger(__name__)


def provider_factory_from_settings(
    cfg: Settings | None = None,
) -> Callable[[AsyncSession], TrafficProvider]:
    cfg = cfg or default_settings
    if cfg.traffic_provider == "tomtom":
        logger.info(
            "Traffic provider: TomTom flow data (speeds measured; vehicle counts and occupancy estimated)"
        )
        return partial(
            TomTomTrafficProvider,
            api_key=cfg.tomtom_api_key.get_secret_value(),
            base_url=cfg.tomtom_base_url,
            min_confidence=cfg.tomtom_min_confidence,
            max_concurrency=cfg.tomtom_max_concurrency,
        )
    return SimulatedTrafficProvider
