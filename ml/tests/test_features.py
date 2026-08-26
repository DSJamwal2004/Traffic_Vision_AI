"""
ml/tests/test_features.py

Unit tests for feature schemas, calendar features, supervised dataset construction,
and NPZ I/O operations.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pytest

from ml.features.builder import (
    build_supervised_dataset_from_tensor,
    extract_features_for_single_window,
)
from ml.features.io import load_supervised_dataset, save_supervised_dataset
from ml.features.schema import (
    DEFAULT_LOOKBACK_STEPS,
    FEATURE_DEFINITIONS,
    FEATURE_NAMES,
    HORIZON_STEPS,
    TARGET_NAMES,
    export_feature_schema_json,
)
from ml.features.temporal import (
    extract_calendar_feature_matrix,
    extract_single_timestamp_calendar_features,
    parse_iso_timestamps,
)


class TestFeatureSchema:
    def test_feature_count_and_uniqueness(self) -> None:
        assert len(FEATURE_NAMES) == 44
        assert len(set(FEATURE_NAMES)) == 44, "Duplicate feature names found in schema!"

    def test_target_count_and_horizons(self) -> None:
        assert len(TARGET_NAMES) == 6
        assert "target_speed_h15" in TARGET_NAMES
        assert "target_speed_h30" in TARGET_NAMES
        assert "target_speed_h60" in TARGET_NAMES
        assert "target_volume_h15" in TARGET_NAMES
        assert "target_volume_h30" in TARGET_NAMES
        assert "target_volume_h60" in TARGET_NAMES

    def test_schema_export_to_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            json_path = Path(tmp_dir) / "feature_schema.json"
            exported = export_feature_schema_json(json_path)
            assert exported.exists()
            assert exported.stat().st_size > 0


class TestTemporalCalendarFeatures:
    def test_rush_hour_classification(self) -> None:
        # Monday 08:30:00 (Rush hour weekday morning)
        mon_morning = "2023-01-09T08:30:00Z"
        feats_mon_morn = extract_single_timestamp_calendar_features(mon_morning)
        # is_weekend = index 2, is_rush_hour = index 3
        assert feats_mon_morn[2] == 0.0
        assert feats_mon_morn[3] == 1.0

        # Monday 17:15:00 (Rush hour weekday evening)
        mon_eve = "2023-01-09T17:15:00Z"
        feats_mon_eve = extract_single_timestamp_calendar_features(mon_eve)
        assert feats_mon_eve[3] == 1.0

        # Monday 13:00:00 (Off-peak weekday)
        mon_noon = "2023-01-09T13:00:00Z"
        feats_mon_noon = extract_single_timestamp_calendar_features(mon_noon)
        assert feats_mon_noon[3] == 0.0

        # Saturday 08:30:00 (Weekend morning - not a commuter rush hour)
        sat_morning = "2023-01-14T08:30:00Z"
        feats_sat = extract_single_timestamp_calendar_features(sat_morning)
        assert feats_sat[2] == 1.0
        assert feats_sat[3] == 0.0

    def test_cyclical_bounds(self) -> None:
        timestamps = [f"2023-01-01T{h:02d}:00:00Z" for h in range(24)]
        matrix = extract_calendar_feature_matrix(timestamps)
        # sin_hour is col 4, cos_hour is col 5
        assert np.all(matrix[:, 4] >= -1.0) and np.all(matrix[:, 4] <= 1.0)
        assert np.all(matrix[:, 5] >= -1.0) and np.all(matrix[:, 5] <= 1.0)
        # Pythagorean identity: sin^2 + cos^2 = 1.0
        np.testing.assert_allclose(matrix[:, 4]**2 + matrix[:, 5]**2, 1.0, atol=1e-5)


class TestSupervisedDatasetIO:
    def test_dataset_save_and_load_roundtrip(self) -> None:
        T, N, F = 25, 3, 3
        tensor = np.random.uniform(10.0, 100.0, (T, N, F)).astype(np.float64)
        timestamps = [f"2023-01-01T{i//12:02d}:{(i%12)*5:02d}:00Z" for i in range(T)]

        dataset = build_supervised_dataset_from_tensor(
            tensor=tensor,
            timestamps=timestamps,
            lookback_steps=12,
            max_horizon_steps=12,
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_npz = Path(tmp_dir) / "test_ds.npz"
            out_meta = Path(tmp_dir) / "test_ds_meta.json"

            save_supervised_dataset(dataset, out_npz, out_meta)
            loaded = load_supervised_dataset(out_npz)

            np.testing.assert_allclose(loaded.X, dataset.X)
            np.testing.assert_allclose(loaded.y, dataset.y)
            assert loaded.feature_names == dataset.feature_names
            assert loaded.target_names == dataset.target_names
            assert loaded.cutoff_timestamps == dataset.cutoff_timestamps
            assert loaded.segment_ids == dataset.segment_ids
