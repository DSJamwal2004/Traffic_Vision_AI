"""
ml/tests/test_schema.py

Unit tests for canonical schema definitions, data contract, and unit conversions.
"""
from __future__ import annotations

import pytest

from ml.preprocessing.schema import (
    CANONICAL_COLUMNS,
    COL_OCCUPANCY,
    COL_SEGMENT_ID,
    COL_SPEED,
    COL_TIMESTAMP,
    COL_VOLUME,
    DatasetProfile,
    KMH_TO_MPH,
    MAX_OCCUPANCY_PERCENT,
    MAX_SPEED_KMH,
    MAX_VOLUME_COUNT,
    MIN_OCCUPANCY_PERCENT,
    MIN_SPEED_KMH,
    MIN_VOLUME_COUNT,
    MPH_TO_KMH,
    SAMPLING_INTERVAL_MINUTES,
)


class TestCanonicalSchema:
    def test_canonical_columns_presence_and_order(self) -> None:
        expected = [
            "timestamp",
            "segment_id",
            "average_speed_kmh",
            "vehicle_count",
            "occupancy_percent",
        ]
        assert CANONICAL_COLUMNS == expected

    def test_sampling_interval_is_five_minutes(self) -> None:
        assert SAMPLING_INTERVAL_MINUTES == 5

    def test_mph_to_kmh_conversion_factor(self) -> None:
        # Standard exact definition: 1 mile = 1.609344 km
        assert MPH_TO_KMH == pytest.approx(1.609344, rel=1e-6)
        assert 60.0 * MPH_TO_KMH == pytest.approx(96.56064, rel=1e-5)
        assert (60.0 * MPH_TO_KMH) * KMH_TO_MPH == pytest.approx(60.0, rel=1e-6)

    def test_physical_limits_bounds(self) -> None:
        assert MIN_SPEED_KMH == 0.0
        assert MAX_SPEED_KMH == 200.0
        assert MIN_VOLUME_COUNT == 0.0
        assert MAX_VOLUME_COUNT == 5000.0
        assert MIN_OCCUPANCY_PERCENT == 0.0
        assert MAX_OCCUPANCY_PERCENT == 100.0


class TestDatasetProfile:
    def test_profile_instantiation(self) -> None:
        profile = DatasetProfile(
            dataset_name="TEST_DATASET",
            num_timestamps=100,
            num_segments=10,
            total_records=1000,
            start_time="2016-07-01T00:00:00Z",
            end_time="2016-07-01T08:15:00Z",
            sampling_interval_minutes=5,
            columns=CANONICAL_COLUMNS,
            missing_values_count=0,
            duplicate_records_count=0,
            speed_min_kmh=10.0,
            speed_max_kmh=120.0,
            speed_mean_kmh=85.5,
            volume_min=5.0,
            volume_max=500.0,
            volume_mean=210.0,
            occupancy_min_percent=0.5,
            occupancy_max_percent=60.0,
            occupancy_mean_percent=8.2,
        )
        assert profile.total_records == 1000
        assert profile.num_timestamps == 100
        assert profile.num_segments == 10
        assert profile.speed_mean_kmh == 85.5
