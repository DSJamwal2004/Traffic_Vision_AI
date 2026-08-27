from pydantic import BaseModel
import uuid
from typing import Optional
from app.models.segment import CongestionLevel

class TrafficReadingInput(BaseModel):
    segment_id: uuid.UUID
    vehicle_count: int
    average_speed_kmh: float
    congestion_level: CongestionLevel
    occupancy_percent: Optional[float] = None
