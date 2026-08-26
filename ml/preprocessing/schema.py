"""
ml/preprocessing/schema.py

Data contract and canonical schema definitions for the Traffic Vision AI ML pipeline.
Establishes standardized naming, unit conversions, and validation thresholds.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Final

# ─── Unit Conversion Constants ────────────────────────────────────────────────
MPH_TO_KMH: Final[float] = 1.609344
KMH_TO_MPH: Final[float] = 1.0 / MPH_TO_KMH

# ─── Canonical Column Names ───────────────────────────────────────────────────
COL_TIMESTAMP: Final[str] = "timestamp"
COL_SEGMENT_ID: Final[str] = "segment_id"
COL_SPEED: Final[str] = "average_speed_kmh"
COL_VOLUME: Final[str] = "vehicle_count"
COL_OCCUPANCY: Final[str] = "occupancy_percent"
COL_CONGESTION: Final[str] = "congestion_level"

CANONICAL_COLUMNS: Final[list[str]] = [
    COL_TIMESTAMP,
    COL_SEGMENT_ID,
    COL_SPEED,
    COL_VOLUME,
    COL_OCCUPANCY,
]

# ─── Physical Bounds & Validation Limits ──────────────────────────────────────
MIN_SPEED_KMH: Final[float] = 0.0
MAX_SPEED_KMH: Final[float] = 200.0

MIN_VOLUME_COUNT: Final[float] = 0.0
MAX_VOLUME_COUNT: Final[float] = 5000.0

MIN_OCCUPANCY_PERCENT: Final[float] = 0.0
MAX_OCCUPANCY_PERCENT: Final[float] = 100.0

SAMPLING_INTERVAL_MINUTES: Final[int] = 5


@dataclass(frozen=True)
class DatasetProfile:
    """Metadata summary of a processed traffic dataset."""
    dataset_name: str
    num_timestamps: int
    num_segments: int
    total_records: int
    start_time: str
    end_time: str
    sampling_interval_minutes: int
    columns: list[str]
    missing_values_count: int
    duplicate_records_count: int
    speed_min_kmh: float
    speed_max_kmh: float
    speed_mean_kmh: float
    volume_min: float
    volume_max: float
    volume_mean: float
    occupancy_min_percent: float
    occupancy_max_percent: float
    occupancy_mean_percent: float
