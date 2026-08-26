"""
ml/tests/test_pune_temporal_split.py

Unit tests verifying chronological cross-session partition for Pune dataset.
Ensures strict temporal ordering across training (days 1-5), validation (days 6-7), and test (day 8).
"""
import json
from pathlib import Path
import numpy as np
import pytest


class TestPuneTemporalSplit:
    def test_chronological_ordering_across_partitions(self) -> None:
        pune_npz = Path("ml/data/processed/pune_supervised.npz")
        meta_json = Path("ml/data/processed/pune_supervised_metadata.json")
        if not pune_npz.exists() or not meta_json.exists():
            pytest.skip("pune_supervised.npz or metadata not present")

        with open(meta_json, "r", encoding="utf-8") as f:
            meta = json.load(f)

        train_dates = meta["train_dates"]
        val_dates = meta["val_dates"]
        test_dates = meta["test_dates"]

        # Strict chronological ordering: max(train) < min(val) < min(test)
        assert max(train_dates) < min(val_dates)
        assert max(val_dates) < min(test_dates)

        assert len(train_dates) == 5
        assert len(val_dates) == 2
        assert len(test_dates) == 1

    def test_partition_sample_counts_and_conservation(self) -> None:
        pune_npz = Path("ml/data/processed/pune_supervised.npz")
        if not pune_npz.exists():
            pytest.skip("pune_supervised.npz not present")

        data = np.load(pune_npz)
        X = data["X"]
        train_idx = data["train_indices"]
        val_idx = data["val_indices"]
        test_idx = data["test_indices"]

        total_samples = len(X)
        assert total_samples == len(train_idx) + len(val_idx) + len(test_idx)

        # Ensure no overlap between partition indices
        set_train = set(train_idx)
        set_val = set(val_idx)
        set_test = set(test_idx)

        assert len(set_train.intersection(set_val)) == 0
        assert len(set_train.intersection(set_test)) == 0
        assert len(set_val.intersection(set_test)) == 0
