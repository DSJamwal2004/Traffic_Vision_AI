"""
ml/data/adapters/base_adapter.py

Unified Canonical Data Contract and Abstract Base Adapter.
Supports multi-source heterogeneous traffic data (PeMS, Pune, urban sensor networks)
without forcing unmeasured physical variables into existence.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Any, Sequence


@dataclass(frozen=True)
class CanonicalTrafficRecord:
    """
    Standardized traffic observation record across international and Indian datasets.

    Fields:
      timestamp:          ISO 8601 UTC timestamp string (e.g. '2023-01-11T09:00:00Z').
      segment_id:         Unique identifier for detector, camera, or road segment.
      dataset_id:         Source dataset tag ('pems08', 'pune_heterogeneous', etc.).
      vehicle_count:      Total or class-specific vehicle count in the interval.
      average_speed_kmh:  Average speed in km/h, or None if unmeasured.
      occupancy_percent:  Roadway occupancy percentage (0-100), or None if unmeasured.
      vehicle_class:      Vehicle category ('all', 'car', 'motorbike', 'bus', 'truck').
      direction:          Movement direction ('ALL', 'UP', 'DOWN', 'LEFT', 'RIGHT').
      location_name:      Human-readable intersection or highway descriptor.
    """
    timestamp: str
    segment_id: str | int
    dataset_id: str
    vehicle_count: float
    average_speed_kmh: float | None = None
    occupancy_percent: float | None = None
    vehicle_class: str = "all"
    direction: str = "ALL"
    location_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize record to dictionary."""
        return asdict(self)


class BaseTrafficAdapter(ABC):
    """Abstract interface for dataset-specific ingestion adapters."""

    @abstractmethod
    def load_raw(self, source_path: str) -> Any:
        """Load raw dataset from source path."""
        ...

    @abstractmethod
    def to_canonical(
        self,
        source_path: str,
        limit_records: int | None = None,
    ) -> list[CanonicalTrafficRecord]:
        """
        Transform raw dataset records into the canonical representation.

        Args:
            source_path: Path to raw dataset file or directory.
            limit_records: Optional limit for testing/sampling.

        Returns:
            List of CanonicalTrafficRecord instances.
        """
        ...

    @abstractmethod
    def get_dataset_metadata(self) -> dict[str, Any]:
        """Return standardized metadata describing dataset provenance and variables."""
        ...
