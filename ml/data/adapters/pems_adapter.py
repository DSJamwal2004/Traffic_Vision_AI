"""
ml/data/adapters/pems_adapter.py

Dataset adapter for Caltrans PeMS highway benchmark datasets (PeMS08, PeMS04).
Transforms (T, N, 3) numpy arrays into canonical traffic records with speed, flow, and occupancy.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ml.data.adapters.base_adapter import BaseTrafficAdapter, CanonicalTrafficRecord
from ml.preprocessing.cleaner import (
    clean_and_validate_tensor,
    convert_units_to_canonical,
)
from ml.preprocessing.temporal import generate_5min_timestamps


class PemsAdapter(BaseTrafficAdapter):
    """Adapter for Caltrans PeMS NPZ datasets."""

    def __init__(self, dataset_name: str = "pems08", start_time: str = "2016-07-01T00:00:00Z") -> None:
        self.dataset_name = dataset_name
        self.start_time = start_time

    def load_raw(self, source_path: str | Path) -> np.ndarray:
        """Load raw 3D tensor from PeMS NPZ archive."""
        data = np.load(source_path)
        return data["data"]

    def to_canonical(
        self,
        source_path: str | Path,
        limit_records: int | None = None,
        num_segments: int | None = None,
        num_steps: int | None = None,
    ) -> list[CanonicalTrafficRecord]:
        """
        Convert PeMS NPZ tensor to canonical traffic records.
        """
        raw_tensor = self.load_raw(source_path)
        T, N, _ = raw_tensor.shape

        if num_steps is not None:
            raw_tensor = raw_tensor[:num_steps, :, :]
            T = raw_tensor.shape[0]

        if num_segments is not None:
            raw_tensor = raw_tensor[:, :num_segments, :]
            N = raw_tensor.shape[1]

        # Convert units (mph -> km/h, occupancy ratio -> %)
        canonical_tensor = convert_units_to_canonical(raw_tensor, speed_in_mph=True, occupancy_as_ratio=True)
        cleaned_tensor, _ = clean_and_validate_tensor(canonical_tensor, interpolate_nans=True)

        timestamps = generate_5min_timestamps(start_time=self.start_time, num_steps=T, step_minutes=5)
        records: list[CanonicalTrafficRecord] = []

        for t_idx, ts in enumerate(timestamps):
            for n_idx in range(N):
                rec = CanonicalTrafficRecord(
                    timestamp=ts,
                    segment_id=n_idx,
                    dataset_id=self.dataset_name,
                    vehicle_count=round(float(cleaned_tensor[t_idx, n_idx, 0]), 1),
                    occupancy_percent=round(float(cleaned_tensor[t_idx, n_idx, 1]), 3),
                    average_speed_kmh=round(float(cleaned_tensor[t_idx, n_idx, 2]), 2),
                    vehicle_class="all",
                    direction="ALL",
                    location_name=f"PeMS-Detector-{n_idx:03d}",
                )
                records.append(rec)
                if limit_records is not None and len(records) >= limit_records:
                    return records

        return records

    def get_dataset_metadata(self) -> dict[str, Any]:
        return {
            "dataset_name": "Caltrans PeMS08",
            "country": "United States",
            "state": "California (District 8, San Bernardino)",
            "road_type": "Freeway / Highway",
            "sampling_interval_minutes": 5,
            "variables_available": ["speed_kmh", "vehicle_count", "occupancy_percent"],
            "vehicle_classes": ["all (aggregated)"],
            "directions": ["ALL (corridor)"],
            "license": "Public Domain / Caltrans Open Access",
        }
