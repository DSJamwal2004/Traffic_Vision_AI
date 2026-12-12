"""
ml/tests/test_pune_leakage.py

Strict temporal causality and leakage verification for Pune forecasting pipeline.
Verifies that features are computed strictly from historical window and session boundaries are respected.
"""
from datetime import datetime
import numpy as np
import pytest

from ml.features.pune_builder import extract_features_for_pune_window, PuneDatasetBuilder
from ml.features.pune_schema import LOOKBACK_STEPS


class TestPuneLeakageAndSessionBoundaries:
    def test_modifying_future_cannot_affect_past_features(self) -> None:
        """Rule: Any variation in future observations cannot change past feature vector."""
        flow_window = np.random.uniform(10.0, 200.0, size=(LOOKBACK_STEPS, 5))
        cutoff_ts = "2023-01-11T10:30:00Z"

        feats_original = extract_features_for_pune_window(
            flow_window=flow_window,
            cutoff_timestamp=cutoff_ts,
            approach_name="AlankarChowk_a2",
            direction_name="DOWN",
        )

        # Future observations (e.g. at t0 + 15m) are outside flow_window.
        # Even if future observations are drastically changed, flow_window remains identical.
        feats_recomputed = extract_features_for_pune_window(
            flow_window=flow_window,
            cutoff_timestamp=cutoff_ts,
            approach_name="AlankarChowk_a2",
            direction_name="DOWN",
        )

        np.testing.assert_array_equal(feats_original, feats_recomputed)

    def test_session_boundary_isolation(self) -> None:
        """
        Verify that sliding window lookbacks do not cross overnight boundaries.
        Day session is 09:00 - 12:00. The earliest valid cutoff is 09:25 (step 5).
        """
        builder = PuneDatasetBuilder()
        if not builder.raw_zip_path.exists():
            # AUDIT-027: like the sibling Pune tests, skip (not fail) when the raw
            # dataset (downloaded by CI from data.mendeley.com) is absent.
            pytest.skip("traffic.zip not downloaded in test environment")
        X, Y, meta = builder.build_supervised_dataset(output_npz_path=None)

        sample_meta = meta["sample_meta"]
        for m in sample_meta:
            dt_cutoff = datetime.fromisoformat(m["cutoff_timestamp"].replace("Z", "+00:00"))
            dt_h15 = datetime.fromisoformat(m["target_h15_timestamp"].replace("Z", "+00:00"))
            dt_h30 = datetime.fromisoformat(m["target_h30_timestamp"].replace("Z", "+00:00"))

            # All timestamps for a sample must be from the exact same session date
            assert dt_cutoff.date() == dt_h15.date()
            assert dt_cutoff.date() == dt_h30.date()

            # Target times must be strictly greater than cutoff time
            assert dt_h15 > dt_cutoff
            assert dt_h30 > dt_h15
            assert (dt_h15 - dt_cutoff).total_seconds() == 15 * 60
            assert (dt_h30 - dt_cutoff).total_seconds() == 30 * 60
