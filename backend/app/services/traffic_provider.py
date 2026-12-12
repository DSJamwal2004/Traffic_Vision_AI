from abc import ABC, abstractmethod
import random
import uuid
from typing import Dict, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.ml.feature_engineering import classify_congestion
from app.schemas.traffic_ingestion import TrafficReadingInput
from app.models.segment import TrafficSegment, CongestionLevel
from app.models.reading import TrafficReading
from app.core.logging import get_logger

logger = get_logger(__name__)

class TrafficProvider(ABC):
    """
    Abstract base class for a live traffic data provider.
    """
    @abstractmethod
    async def get_current_readings(self) -> List[TrafficReadingInput]:
        """Fetch the current traffic readings from the provider."""
        pass


class SimulatedTrafficProvider(TrafficProvider):
    """
    A simulated traffic provider (random walk; not deterministic).
    It seeds its initial state from the latest database readings, then gradually evolves.
    """
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self._state: Dict[uuid.UUID, dict] = {}
        self._initialized = False

    def use_session(self, session: AsyncSession) -> None:
        """Rebind to a fresh per-tick session (the simulation state is kept in memory)."""
        self.session = session

    @staticmethod
    def _determine_congestion(speed_kmh: float, speed_limit_kmh: int) -> CongestionLevel:
        """Same taxonomy as forecasts: speed as a share of the posted limit (AUDIT-007)."""
        return CongestionLevel(classify_congestion(speed_kmh, speed_limit_kmh))

    async def _initialize_state(self) -> None:
        # Load segments and their latest reading
        segments_result = await self.session.execute(select(TrafficSegment))
        segments = segments_result.scalars().all()

        for segment in segments:
            # Get latest reading
            stmt = (
                select(TrafficReading)
                .where(TrafficReading.segment_id == segment.id)
                .order_by(TrafficReading.recorded_at.desc())
                .limit(1)
            )
            result = await self.session.execute(stmt)
            latest = result.scalar_one_or_none()

            if latest:
                v = latest.vehicle_count
                speed = latest.average_speed_kmh
            else:
                v = int(segment.speed_limit_kmh * 15 * 0.4)
                speed = segment.speed_limit_kmh * 0.8

            # Store the state
            self._state[segment.id] = {
                "base_capacity": segment.speed_limit_kmh * 15,
                "speed_limit": segment.speed_limit_kmh,
                "current_volume": v,
                "current_speed": speed
            }
        
        self._initialized = True
        logger.info(f"SimulatedTrafficProvider initialized with {len(self._state)} segments.")

    async def get_current_readings(self) -> List[TrafficReadingInput]:
        if not self._initialized:
            await self._initialize_state()

        readings = []
        for seg_id, state in self._state.items():
            cap = state["base_capacity"]
            limit = state["speed_limit"]
            curr_v = state["current_volume"]
            curr_s = state["current_speed"]

            # Small random walk for volume
            noise_v = random.uniform(-0.05, 0.05) * cap
            new_v = max(0, min(cap * 1.5, curr_v + noise_v))
            
            # Speed relates to volume
            density = new_v / max(1.0, cap)
            target_speed = limit * (1.0 - (density * 0.7))
            target_speed = max(5.0, min(limit, target_speed))

            # Gradual speed change
            new_s = curr_s + (target_speed - curr_s) * 0.2
            
            # Classify the reported (rounded) speed so the label always matches it.
            c_level = self._determine_congestion(round(new_s, 2), limit)

            # Update state
            state["current_volume"] = new_v
            state["current_speed"] = new_s

            readings.append(
                TrafficReadingInput(
                    segment_id=seg_id,
                    vehicle_count=int(new_v),
                    average_speed_kmh=round(new_s, 2),
                    congestion_level=c_level,
                    occupancy_percent=min(100.0, round(density * 100, 2))
                )
            )
            
        return readings
