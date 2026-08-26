"""
ml/tests/test_pune_features.py

Unit tests for Pune feature schema and window feature extractor.
"""
import numpy as np
import pytest

from ml.features.pune_builder import extract_features_for_pune_window
from ml.features.pune_schema import (
    LOOKBACK_STEPS,
    PUNE_APPROACHES,
    PUNE_DIRECTIONS,
    PUNE_FEATURE_NAMES,
    export_pune_feature_schema_json,
)


class TestPuneFeatureSchema:
    def test_feature_count_and_uniqueness(self) -> None:
        assert len(PUNE_FEATURE_NAMES) == 30
        assert len(set(PUNE_FEATURE_NAMES)) == 30

    def test_schema_json_export(self, tmp_path) -> None:
        out_f = tmp_path / "pune_schema.json"
        res = export_pune_feature_schema_json(out_f)
        assert res.exists()


class TestPuneFeatureExtraction:
    def test_window_feature_shape_and_types(self) -> None:
        # 6 steps x 5 channels [total, motorbike, car, truck, bus]
        flow_window = np.ones((LOOKBACK_STEPS, 5), dtype=np.float64) * 100.0
        flow_window[:, 1] = 50.0  # motorbike
        flow_window[:, 2] = 30.0  # car
        flow_window[:, 3] = 10.0  # truck
        flow_window[:, 4] = 10.0  # bus

        feats = extract_features_for_pune_window(
            flow_window=flow_window,
            cutoff_timestamp="2023-01-11T10:30:00Z",
            approach_name="AlankarChowk_a2",
            direction_name="UP",
        )

        assert feats.shape == (30,)
        assert not np.isnan(feats).any()
        assert not np.isinf(feats).any()

        # Check modal ratios
        # motorbike ratio = 50 / 100 = 0.5
        assert feats[17] == pytest.approx(0.5)
        # car ratio = 30 / 100 = 0.3
        assert feats[18] == pytest.approx(0.3)
        # heavy ratio = (10 + 10) / 100 = 0.2
        assert feats[19] == pytest.approx(0.2)

    def test_invalid_window_shape_raises(self) -> None:
        invalid_window = np.ones((4, 5))
        with pytest.raises(ValueError, match="Expected flow_window shape"):
            extract_features_for_pune_window(
                invalid_window,
                "2023-01-11T10:30:00Z",
                "AlankarChowk_a2",
                "UP",
            )
