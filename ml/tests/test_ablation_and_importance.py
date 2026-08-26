"""
ml/tests/test_ablation_and_importance.py

Unit tests for feature importance extraction and feature family ablation study.
"""
from __future__ import annotations

import numpy as np
import pytest
from sklearn.ensemble import RandomForestRegressor

from ml.evaluation.explainability import (
    extract_tree_feature_importance,
    run_feature_ablation_study,
)
from ml.features.builder import SupervisedDataset
from ml.features.schema import FEATURE_NAMES, TARGET_NAMES
from ml.training.split import time_aware_train_val_test_split


@pytest.fixture
def mock_split_dataset() -> SupervisedDataset:
    T, N, F, K = 60, 2, 44, 6
    total_samples = T * N

    X = np.random.uniform(10.0, 100.0, (total_samples, F)).astype(np.float32)
    y = np.random.uniform(10.0, 100.0, (total_samples, K)).astype(np.float32)

    cutoff_ts = [f"2023-01-01T{t//12:02d}:{(t%12)*5:02d}:00Z" for t in range(T) for _ in range(N)]
    seg_ids = [0, 1] * T
    sample_idx = np.zeros((total_samples, 2), dtype=np.int32)

    return SupervisedDataset(
        X=X,
        y=y,
        feature_names=FEATURE_NAMES,
        target_names=TARGET_NAMES,
        cutoff_timestamps=cutoff_ts,
        segment_ids=seg_ids,
        sample_indices=sample_idx,
    )


class TestExplainability:
    def test_extract_tree_feature_importance(self) -> None:
        N, F = 100, 44
        X = np.random.randn(N, F).astype(np.float32)
        y = X[:, 1] * 3.0 + np.random.randn(N)

        rf = RandomForestRegressor(n_estimators=5, max_depth=4, random_state=42)
        rf.fit(X, y)

        importances = extract_tree_feature_importance(rf)
        assert len(importances) == 44
        # First element should be tuple (name, score)
        assert isinstance(importances[0][0], str)
        assert isinstance(importances[0][1], float)
        # Importances must be descending
        scores = [score for _, score in importances]
        assert scores == sorted(scores, reverse=True)

    def test_run_feature_ablation_study(self, mock_split_dataset: SupervisedDataset) -> None:
        split = time_aware_train_val_test_split(mock_split_dataset, 0.70, 0.15, 0.15)
        ablation_res = run_feature_ablation_study(split, target_idx=0, train_subsample=100)

        expected_groups = [
            "All 44 Features",
            "No Calendar Features (-8)",
            "No Rolling Statistics (-14)",
            "No Causal Lags (-17)",
            "No Momentum Deltas (-4)",
        ]
        for g in expected_groups:
            assert g in ablation_res
            assert ablation_res[g].mae > 0.0
