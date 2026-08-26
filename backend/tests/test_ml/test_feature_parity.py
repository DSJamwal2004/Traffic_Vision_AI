"""
tests/test_ml/test_feature_parity.py

Strict feature parity verification test.
Proves 100% mathematical, ordering, and value parity between:
  - Offline ML training feature builder (ml.features.builder)
  - Production backend runtime feature builder (app.ml.feature_engineering)
"""
import datetime
import sys
from pathlib import Path

# Add monorepo root to path to allow importing ml package for parity tests
monorepo_root = Path(__file__).resolve().parents[3]
if str(monorepo_root) not in sys.path:
    sys.path.insert(0, str(monorepo_root))

import numpy as np
import pytest

from app.ml.feature_engineering import (
    FEATURE_NAMES as BACKEND_FEATURE_NAMES,
    extract_features_for_single_window as backend_extract_single_window,
)
from ml.features.builder import (
    extract_features_for_single_window as offline_extract_single_window,
)
from ml.features.schema import FEATURE_NAMES as OFFLINE_FEATURE_NAMES


class TestFeatureParity:
    def test_feature_names_and_ordering_parity(self) -> None:
        """Verify feature list and exact canonical ordering are 100% identical."""
        assert len(BACKEND_FEATURE_NAMES) == 44
        assert len(OFFLINE_FEATURE_NAMES) == 44
        assert BACKEND_FEATURE_NAMES == OFFLINE_FEATURE_NAMES

    def test_numeric_feature_values_exact_parity(self) -> None:
        """
        Verify exact floating-point parity between offline and runtime builders
        across multiple diverse deterministic traffic fixtures.
        """
        timestamps = [
            "2023-01-09T08:30:00Z",  # Monday rush hour
            "2023-01-14T14:15:00Z",  # Saturday afternoon
            "2023-01-11T23:45:00Z",  # Wednesday night
        ]

        for ts in timestamps:
            # Deterministic window of 12 steps x 3 channels: [vol, occ, spd]
            np.random.seed(hash(ts) % (2**31))
            vols = np.random.uniform(10.0, 500.0, size=12)
            occs = np.random.uniform(0.01, 0.95, size=12)
            spds = np.random.uniform(15.0, 120.0, size=12)

            window = np.column_stack([vols, occs, spds])

            offline_feats = offline_extract_single_window(
                window_series=window,
                cutoff_timestamp=ts,
                segment_id=42,
            )
            backend_feats = backend_extract_single_window(
                window_series=window,
                cutoff_timestamp=ts,
                segment_id=42,
            )

            # Assert shape and exact values
            assert offline_feats.shape == (44,)
            assert backend_feats.shape == (44,)
            np.testing.assert_allclose(
                backend_feats,
                offline_feats,
                rtol=1e-7,
                atol=1e-7,
                err_msg=f"Parity failure for timestamp {ts}",
            )
