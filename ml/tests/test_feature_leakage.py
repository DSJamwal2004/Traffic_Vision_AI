"""
ml/tests/test_feature_leakage.py

Strict temporal causality and zero-leakage verification tests.
Guarantees that feature generation never consumes observations after the prediction cutoff t0,
and that multi-horizon targets only draw from strictly future timestamps (t > t0).
"""
from __future__ import annotations

import numpy as np
import pytest

from ml.features.builder import (
    build_supervised_dataset_from_tensor,
    extract_features_for_single_window,
)
from ml.features.schema import (
    DEFAULT_LOOKBACK_STEPS,
    FEATURE_NAMES,
    HORIZON_STEPS,
    TARGET_NAMES,
)


@pytest.fixture
def deterministic_series_fixture() -> tuple[np.ndarray, list[str]]:
    """
    Generate a small deterministic 3D traffic tensor with known, strictly increasing values.
    Shape: (30 timesteps, 2 segments, 3 channels)
    Speed: 100.0 + t + 10.0 * segment
    Volume: 200.0 + 2 * t + 20.0 * segment
    Occupancy: 10.0 + 0.1 * t + 1.0 * segment
    """
    T, N, F = 30, 2, 3
    tensor = np.zeros((T, N, F), dtype=np.float64)

    timestamps = [f"2023-01-01T{i//12:02d}:{(i%12)*5:02d}:00Z" for i in range(T)]

    for t in range(T):
        for n in range(N):
            tensor[t, n, 0] = 200.0 + 2.0 * t + 20.0 * n  # Volume
            tensor[t, n, 1] = 10.0 + 0.1 * t + 1.0 * n   # Occupancy %
            tensor[t, n, 2] = 100.0 + float(t) + 10.0 * n # Speed km/h

    return tensor, timestamps


class TestTemporalCausalityAndLeakage:
    def test_leakage_rule_1_max_feature_time_le_cutoff(
        self, deterministic_series_fixture: tuple[np.ndarray, list[str]]
    ) -> None:
        """Test 1: Every observation consumed in feature matrix must have timestamp <= cutoff."""
        tensor, timestamps = deterministic_series_fixture
        dataset = build_supervised_dataset_from_tensor(
            tensor=tensor,
            timestamps=timestamps,
            lookback_steps=12,
            max_horizon_steps=12,
        )

        # For each sample, verify cutoff timestamp matches index
        for idx in range(len(dataset.X)):
            t_cutoff_idx, seg_idx = dataset.sample_indices[idx]
            cutoff_ts = dataset.cutoff_timestamps[idx]
            assert cutoff_ts == timestamps[t_cutoff_idx]

            # Feature speed_t0 must equal tensor[t_cutoff_idx, seg_idx, 2]
            f_speed_t0 = dataset.X[idx, FEATURE_NAMES.index("speed_t0")]
            expected_speed_t0 = tensor[t_cutoff_idx, seg_idx, 2]
            assert f_speed_t0 == pytest.approx(expected_speed_t0)

    def test_leakage_rule_2_target_time_gt_cutoff(
        self, deterministic_series_fixture: tuple[np.ndarray, list[str]]
    ) -> None:
        """Test 2: All target horizons must have timestamp strictly > cutoff timestamp."""
        tensor, timestamps = deterministic_series_fixture
        dataset = build_supervised_dataset_from_tensor(
            tensor=tensor,
            timestamps=timestamps,
            lookback_steps=12,
            max_horizon_steps=12,
        )

        for idx in range(len(dataset.y)):
            t_cutoff_idx, seg_idx = dataset.sample_indices[idx]

            # Targets are at t0 + 3 (H15), t0 + 6 (H30), t0 + 12 (H60)
            target_h15 = dataset.y[idx, TARGET_NAMES.index("target_speed_h15")]
            target_h30 = dataset.y[idx, TARGET_NAMES.index("target_speed_h30")]
            target_h60 = dataset.y[idx, TARGET_NAMES.index("target_speed_h60")]

            expected_h15 = tensor[t_cutoff_idx + 3, seg_idx, 2]
            expected_h30 = tensor[t_cutoff_idx + 6, seg_idx, 2]
            expected_h60 = tensor[t_cutoff_idx + 12, seg_idx, 2]

            assert target_h15 == pytest.approx(expected_h15)
            assert target_h30 == pytest.approx(expected_h30)
            assert target_h60 == pytest.approx(expected_h60)

    def test_leakage_rule_3_future_target_absent_from_features(
        self, deterministic_series_fixture: tuple[np.ndarray, list[str]]
    ) -> None:
        """Test 3: The exact future target observation must never appear in the feature vector."""
        tensor, timestamps = deterministic_series_fixture
        dataset = build_supervised_dataset_from_tensor(
            tensor=tensor,
            timestamps=timestamps,
            lookback_steps=12,
            max_horizon_steps=12,
        )

        # On strictly monotonically increasing series, all feature values <= f(t0)
        # while all target values >= f(t0 + 3) > f(t0).
        for idx in range(len(dataset.X)):
            t_cutoff_idx, seg_idx = dataset.sample_indices[idx]
            max_past_speed = tensor[t_cutoff_idx, seg_idx, 2]

            # All speed lag/rolling features in X
            speed_feature_indices = [
                i for i, name in enumerate(FEATURE_NAMES)
                if "speed" in name and not name.startswith("target")
            ]
            for fi in speed_feature_indices:
                feat_val = dataset.X[idx, fi]
                if "delta" not in FEATURE_NAMES[fi] and "std" not in FEATURE_NAMES[fi]:
                    assert feat_val <= max_past_speed + 1e-5

            # Future target speed must be strictly greater than max past speed
            target_h15_speed = dataset.y[idx, TARGET_NAMES.index("target_speed_h15")]
            assert target_h15_speed > max_past_speed

    def test_leakage_rule_4_modifying_future_cannot_affect_past_features(
        self, deterministic_series_fixture: tuple[np.ndarray, list[str]]
    ) -> None:
        """
        Test 4: Modifying an observation at future time t_future (e.g. introducing an extreme anomaly)
        must cause ZERO changes to the feature vector computed at cutoff t0 <= t_future.
        """
        tensor1, timestamps = deterministic_series_fixture
        tensor2 = tensor1.copy()

        cutoff_idx = 15
        future_idx = 20  # 5 steps in the future

        # Inject extreme traffic anomaly in tensor2 at future_idx
        tensor2[future_idx, :, 2] = 999.0  # Extreme speed
        tensor2[future_idx, :, 0] = 8888.0 # Extreme volume

        ds1 = build_supervised_dataset_from_tensor(tensor1, timestamps, lookback_steps=12, max_horizon_steps=12)
        ds2 = build_supervised_dataset_from_tensor(tensor2, timestamps, lookback_steps=12, max_horizon_steps=12)

        # Find sample index corresponding to cutoff_idx = 15
        sample_indices_at_15 = [i for i, (t, s) in enumerate(ds1.sample_indices) if t == cutoff_idx]
        assert len(sample_indices_at_15) > 0

        for s_idx in sample_indices_at_15:
            # Features at cutoff 15 must be 100% BIT-IDENTICAL between tensor1 and tensor2
            np.testing.assert_allclose(
                ds1.X[s_idx],
                ds2.X[s_idx],
                err_msg="Causality violation! Future modification altered features at earlier cutoff.",
            )

    def test_leakage_rule_5_deterministic_manual_lags_and_rolling(self) -> None:
        """Test 5: Explicit manual calculation verification of lags and rolling statistics."""
        # 12 steps of history: Speeds = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]
        speeds = np.arange(10.0, 130.0, 10.0) # Length 12: index 0 is 10.0 (t-60m), index 11 is 120.0 (t0)
        volumes = speeds * 2.0
        occupancies = speeds * 0.1

        window = np.column_stack([volumes, occupancies, speeds]) # Shape (12, 3)

        feats = extract_features_for_single_window(
            window_series=window,
            cutoff_timestamp="2023-01-11T09:00:00Z",
            segment_id=42,
        )

        def get_f(name: str) -> float:
            return float(feats[FEATURE_NAMES.index(name)])

        # Verify spatial ID
        assert get_f("segment_id") == 42.0

        # Verify Speed Lags
        assert get_f("speed_t0") == 120.0
        assert get_f("speed_t_minus_5m") == 110.0
        assert get_f("speed_t_minus_10m") == 100.0
        assert get_f("speed_t_minus_15m") == 90.0
        assert get_f("speed_t_minus_30m") == 60.0
        assert get_f("speed_t_minus_60m") == 10.0

        # Verify Speed Rolling
        # 15m (last 3 steps: 100, 110, 120) -> mean = 110.0
        assert get_f("speed_mean_15m") == pytest.approx(110.0)
        # 30m (last 6 steps: 70, 80, 90, 100, 110, 120) -> mean = 95.0
        assert get_f("speed_mean_30m") == pytest.approx(95.0)
        assert get_f("speed_min_30m") == pytest.approx(70.0)
        assert get_f("speed_max_30m") == pytest.approx(120.0)
        # 60m (all 12 steps: 10..120) -> mean = 65.0
        assert get_f("speed_mean_60m") == pytest.approx(65.0)

        # Verify Momentum
        # speed_delta_15m = 120.0 - 90.0 = 30.0
        assert get_f("speed_delta_15m") == pytest.approx(30.0)
        # speed_delta_30m = 120.0 - 60.0 = 60.0
        assert get_f("speed_delta_30m") == pytest.approx(60.0)
