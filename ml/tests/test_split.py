"""
ml/tests/test_split.py

Unit tests for time-aware chronological dataset splitting.
Verifies temporal ordering, non-overlap between train/validation/test, and ratio compliance.
"""
from __future__ import annotations

import numpy as np
import pytest

from ml.features.builder import SupervisedDataset
from ml.training.split import time_aware_train_val_test_split


@pytest.fixture
def mock_supervised_dataset() -> SupervisedDataset:
    """Create a mock SupervisedDataset spanning 100 timesteps x 2 segments."""
    T, N, F, K = 100, 2, 44, 6
    total_samples = T * N

    X = np.random.randn(total_samples, F).astype(np.float32)
    y = np.random.randn(total_samples, K).astype(np.float32)

    cutoff_ts: list[str] = []
    seg_ids: list[int] = []
    sample_idx = np.empty((total_samples, 2), dtype=np.int32)

    idx = 0
    for t in range(T):
        ts = f"2023-01-01T{t//12:02d}:{(t%12)*5:02d}:00Z"
        for s in range(N):
            cutoff_ts.append(ts)
            seg_ids.append(s)
            sample_idx[idx] = (t, s)
            idx += 1

    return SupervisedDataset(
        X=X,
        y=y,
        feature_names=[f"f_{i}" for i in range(F)],
        target_names=[f"tgt_{i}" for i in range(K)],
        cutoff_timestamps=cutoff_ts,
        segment_ids=seg_ids,
        sample_indices=sample_idx,
    )


class TestTimeAwareSplit:
    def test_invalid_ratios_raise_error(self, mock_supervised_dataset: SupervisedDataset) -> None:
        with pytest.raises(ValueError, match="Ratios must sum to 1.0"):
            time_aware_train_val_test_split(mock_supervised_dataset, 0.8, 0.2, 0.2)

    def test_chronological_ordering_strict_inequality(
        self, mock_supervised_dataset: SupervisedDataset
    ) -> None:
        split = time_aware_train_val_test_split(
            mock_supervised_dataset,
            train_ratio=0.70,
            val_ratio=0.15,
            test_ratio=0.15,
        )

        max_train = max(split.train_cutoffs)
        min_val = min(split.val_cutoffs)
        max_val = max(split.val_cutoffs)
        min_test = min(split.test_cutoffs)

        # Strict chronological ordering without temporal overlap
        assert max_train < min_val, f"Train overlaps with Val: {max_train} >= {min_val}"
        assert max_val < min_test, f"Val overlaps with Test: {max_val} >= {min_test}"

    def test_partition_sample_counts_and_conservation(
        self, mock_supervised_dataset: SupervisedDataset
    ) -> None:
        split = time_aware_train_val_test_split(
            mock_supervised_dataset,
            train_ratio=0.70,
            val_ratio=0.15,
            test_ratio=0.15,
        )

        total_input_samples = len(mock_supervised_dataset.X)
        total_split_samples = split.train_size + split.val_size + split.test_size

        assert total_split_samples == total_input_samples
        # 100 timesteps -> 70 train, 15 val, 15 test (each with 2 segments -> 140, 30, 30)
        assert split.train_size == 140
        assert split.val_size == 30
        assert split.test_size == 30
