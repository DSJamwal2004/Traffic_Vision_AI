"""
ml/tests/test_alignment.py

Unit tests for timestamp generation, 5-minute alignment verification,
tensor unrolling, and segment grouping.
"""
from __future__ import annotations

import numpy as np
import pytest

from ml.preprocessing.schema import (
    COL_OCCUPANCY,
    COL_SEGMENT_ID,
    COL_SPEED,
    COL_TIMESTAMP,
    COL_VOLUME,
)
from ml.preprocessing.temporal import (
    generate_5min_timestamps,
    group_by_segment,
    unroll_tensor_to_records,
    verify_temporal_continuity,
)


class TestTimestampGeneration:
    def test_generates_correct_count_and_intervals(self) -> None:
        start = "2016-07-01T00:00:00Z"
        ts = generate_5min_timestamps(start_time=start, num_steps=12, step_minutes=5)
        assert len(ts) == 12
        assert ts[0] == "2016-07-01T00:00:00Z"
        assert ts[1] == "2016-07-01T00:05:00Z"
        assert ts[2] == "2016-07-01T00:10:00Z"
        assert ts[11] == "2016-07-01T00:55:00Z"

    def test_verify_continuity_valid_series(self) -> None:
        ts = generate_5min_timestamps("2016-07-01T00:00:00Z", 288, 5)
        is_cont, errors = verify_temporal_continuity(ts, 5)
        assert is_cont is True
        assert len(errors) == 0

    def test_verify_continuity_detects_gap(self) -> None:
        ts = ["2016-07-01T00:00:00Z", "2016-07-01T00:05:00Z", "2016-07-01T00:15:00Z"]  # 10m gap
        is_cont, errors = verify_temporal_continuity(ts, 5)
        assert is_cont is False
        assert len(errors) == 1

    def test_verify_continuity_detects_non_monotonic(self) -> None:
        ts = ["2016-07-01T00:10:00Z", "2016-07-01T00:05:00Z"]
        is_cont, errors = verify_temporal_continuity(ts, 5)
        assert is_cont is False
        assert len(errors) == 1


class TestUnrollAndGroupBySegment:
    def test_unroll_tensor_to_records_shape_and_keys(self) -> None:
        T, N, F = 3, 2, 3
        tensor = np.zeros((T, N, F))
        # Set specific sample values:
        # Time 0, Seg 1: Speed=90.5, Volume=150.0, Occupancy=12.5
        tensor[0, 1, 0] = 150.0  # Volume
        tensor[0, 1, 1] = 12.5   # Occ
        tensor[0, 1, 2] = 90.5   # Speed

        timestamps = ["2016-07-01T00:00:00Z", "2016-07-01T00:05:00Z", "2016-07-01T00:10:00Z"]
        segment_ids = [101, 102]

        records = unroll_tensor_to_records(tensor, timestamps, segment_ids)
        assert len(records) == 6  # 3 * 2

        # Find record for Seg 102 at Time 0
        rec = next(r for r in records if r[COL_SEGMENT_ID] == 102 and r[COL_TIMESTAMP] == timestamps[0])
        assert rec[COL_SPEED] == pytest.approx(90.5)
        assert rec[COL_VOLUME] == pytest.approx(150.0)
        assert rec[COL_OCCUPANCY] == pytest.approx(12.5)

    def test_group_by_segment_chronological_order(self) -> None:
        records = [
            {COL_TIMESTAMP: "2016-07-01T00:10:00Z", COL_SEGMENT_ID: 1, COL_SPEED: 80.0, COL_VOLUME: 100.0, COL_OCCUPANCY: 5.0},
            {COL_TIMESTAMP: "2016-07-01T00:00:00Z", COL_SEGMENT_ID: 1, COL_SPEED: 85.0, COL_VOLUME: 90.0, COL_OCCUPANCY: 4.5},
            {COL_TIMESTAMP: "2016-07-01T00:05:00Z", COL_SEGMENT_ID: 1, COL_SPEED: 82.0, COL_VOLUME: 95.0, COL_OCCUPANCY: 4.8},
            {COL_TIMESTAMP: "2016-07-01T00:00:00Z", COL_SEGMENT_ID: 2, COL_SPEED: 95.0, COL_VOLUME: 120.0, COL_OCCUPANCY: 6.0},
        ]

        grouped = group_by_segment(records)
        assert set(grouped.keys()) == {1, 2}
        assert len(grouped[1]) == 3
        assert len(grouped[2]) == 1

        # Check sorted order for Segment 1
        assert grouped[1][0][COL_TIMESTAMP] == "2016-07-01T00:00:00Z"
        assert grouped[1][1][COL_TIMESTAMP] == "2016-07-01T00:05:00Z"
        assert grouped[1][2][COL_TIMESTAMP] == "2016-07-01T00:10:00Z"
