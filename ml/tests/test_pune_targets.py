"""
ml/tests/test_pune_targets.py

Unit tests for Pune future target definitions and horizon alignment.
"""
from pathlib import Path
import numpy as np
import pytest

from ml.features.pune_schema import PUNE_TARGET_NAMES


class TestPuneTargets:
    def test_target_names_and_count(self) -> None:
        assert len(PUNE_TARGET_NAMES) == 6
        assert "target_total_flow_h15" in PUNE_TARGET_NAMES
        assert "target_total_flow_h30" in PUNE_TARGET_NAMES
        assert "target_motorbike_flow_h15" in PUNE_TARGET_NAMES
        assert "target_car_flow_h15" in PUNE_TARGET_NAMES
        assert "target_bus_flow_h15" in PUNE_TARGET_NAMES
        assert "target_truck_flow_h15" in PUNE_TARGET_NAMES

    def test_supervised_target_matrix_validity(self) -> None:
        pune_npz = Path("ml/data/processed/pune_supervised.npz")
        if not pune_npz.exists():
            pytest.skip("pune_supervised.npz not generated yet")

        data = np.load(pune_npz)
        Y = data["Y"]

        assert Y.ndim == 2
        assert Y.shape[1] == 6
        assert (Y >= 0.0).all(), "Vehicle counts cannot be negative"
        assert not np.isnan(Y).any()
        assert not np.isinf(Y).any()
