"""
ml/training/split.py

Strict time-aware chronological splitting for traffic forecasting.
Enforces Train < Validation < Test ordering without temporal overlap or future leakage.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

from ml.features.builder import SupervisedDataset


@dataclass(frozen=True)
class ChronologicalSplit:
    """Container for time-split feature and target matrices."""
    X_train: np.ndarray
    y_train: np.ndarray
    X_val: np.ndarray
    y_val: np.ndarray
    X_test: np.ndarray
    y_test: np.ndarray
    train_cutoffs: list[str]
    val_cutoffs: list[str]
    test_cutoffs: list[str]
    feature_names: list[str]
    target_names: list[str]

    @property
    def train_size(self) -> int:
        return int(self.X_train.shape[0])

    @property
    def val_size(self) -> int:
        return int(self.X_val.shape[0])

    @property
    def test_size(self) -> int:
        return int(self.X_test.shape[0])

    @property
    def train_date_range(self) -> tuple[str, str]:
        return (self.train_cutoffs[0], self.train_cutoffs[-1])

    @property
    def val_date_range(self) -> tuple[str, str]:
        return (self.val_cutoffs[0], self.val_cutoffs[-1])

    @property
    def test_date_range(self) -> tuple[str, str]:
        return (self.test_cutoffs[0], self.test_cutoffs[-1])


def time_aware_train_val_test_split(
    dataset: SupervisedDataset,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> ChronologicalSplit:
    """
    Split a SupervisedDataset chronologically into Train (70%), Validation (15%), and Test (15%).

    The split is performed on the sorted unique cutoff timestamps to ensure that all segments
    for a given timestamp remain in the same temporal partition, and that no future observations
    leak into training or validation.

    Args:
        dataset: SupervisedDataset instance.
        train_ratio: Proportion for training (default: 0.70).
        val_ratio: Proportion for validation (default: 0.15).
        test_ratio: Proportion for test (default: 0.15).

    Returns:
        ChronologicalSplit dataclass.
    """
    if not np.isclose(train_ratio + val_ratio + test_ratio, 1.0):
        raise ValueError(
            f"Ratios must sum to 1.0, got train={train_ratio}, val={val_ratio}, test={test_ratio}"
        )

    # Unique cutoff timestamps in chronological order
    unique_cutoffs = sorted(list(set(dataset.cutoff_timestamps)))
    total_cutoffs = len(unique_cutoffs)

    if total_cutoffs < 10:
        raise ValueError(f"Too few unique cutoffs ({total_cutoffs}) for 3-way time split.")

    n_train_cutoffs = int(np.floor(total_cutoffs * train_ratio))
    n_val_cutoffs = int(np.floor(total_cutoffs * val_ratio))
    # Test gets the remainder to ensure exact coverage
    n_test_cutoffs = total_cutoffs - (n_train_cutoffs + n_val_cutoffs)

    train_cutoff_set = set(unique_cutoffs[:n_train_cutoffs])
    val_cutoff_set = set(unique_cutoffs[n_train_cutoffs : n_train_cutoffs + n_val_cutoffs])
    test_cutoff_set = set(unique_cutoffs[n_train_cutoffs + n_val_cutoffs :])

    # Temporal boundary verification
    max_train_ts = unique_cutoffs[n_train_cutoffs - 1]
    min_val_ts = unique_cutoffs[n_train_cutoffs]
    max_val_ts = unique_cutoffs[n_train_cutoffs + n_val_cutoffs - 1]
    min_test_ts = unique_cutoffs[n_train_cutoffs + n_val_cutoffs]

    if not (max_train_ts < min_val_ts < max_val_ts < min_test_ts):
        raise ValueError(
            f"Chronological ordering violation: train_max={max_train_ts}, val_min={min_val_ts}, "
            f"val_max={max_val_ts}, test_min={min_test_ts}"
        )

    # Map each sample to its partition
    train_mask = np.array([ts in train_cutoff_set for ts in dataset.cutoff_timestamps])
    val_mask = np.array([ts in val_cutoff_set for ts in dataset.cutoff_timestamps])
    test_mask = np.array([ts in test_cutoff_set for ts in dataset.cutoff_timestamps])

    train_cutoffs_ordered = [ts for ts in dataset.cutoff_timestamps if ts in train_cutoff_set]
    val_cutoffs_ordered = [ts for ts in dataset.cutoff_timestamps if ts in val_cutoff_set]
    test_cutoffs_ordered = [ts for ts in dataset.cutoff_timestamps if ts in test_cutoff_set]

    return ChronologicalSplit(
        X_train=dataset.X[train_mask],
        y_train=dataset.y[train_mask],
        X_val=dataset.X[val_mask],
        y_val=dataset.y[val_mask],
        X_test=dataset.X[test_mask],
        y_test=dataset.y[test_mask],
        train_cutoffs=train_cutoffs_ordered,
        val_cutoffs=val_cutoffs_ordered,
        test_cutoffs=test_cutoffs_ordered,
        feature_names=dataset.feature_names,
        target_names=dataset.target_names,
    )
