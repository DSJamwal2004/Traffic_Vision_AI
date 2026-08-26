"""
ml/tests/test_experiment_runner.py

Unit tests for experiment runner and report generation.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pytest

from ml.features.builder import SupervisedDataset
from ml.features.schema import FEATURE_NAMES, TARGET_NAMES
from ml.training.runner import run_full_benchmark_suite, run_single_experiment
from ml.training.split import time_aware_train_val_test_split


@pytest.fixture
def mock_dataset_file() -> tuple[Path, tempfile.TemporaryDirectory]:
    tmp_dir = tempfile.TemporaryDirectory()
    npz_path = Path(tmp_dir.name) / "mock_supervised.npz"

    T, N, F, K = 50, 2, 44, 6
    total_samples = T * N

    X = np.random.uniform(10.0, 100.0, (total_samples, F)).astype(np.float32)
    X[:, 0] = np.tile([0, 1], T)
    X[:, 36] = np.random.choice(range(24), total_samples)
    X[:, 37] = np.random.choice(range(7), total_samples)
    y = np.random.uniform(10.0, 100.0, (total_samples, K)).astype(np.float32)

    cutoff_ts = [f"2023-01-01T{t//12:02d}:{(t%12)*5:02d}:00Z" for t in range(T) for _ in range(N)]
    seg_ids = [0, 1] * T
    sample_idx = np.zeros((total_samples, 2), dtype=np.int32)

    np.savez_compressed(
        npz_path,
        X=X,
        y=y,
        feature_names=np.array(FEATURE_NAMES, dtype=object),
        target_names=np.array(TARGET_NAMES, dtype=object),
        cutoff_timestamps=np.array(cutoff_ts, dtype=object),
        segment_ids=np.array(seg_ids, dtype=np.int32),
        sample_indices=sample_idx,
    )

    return npz_path, tmp_dir


class TestExperimentRunner:
    def test_run_single_experiment(self, mock_dataset_file: tuple[Path, tempfile.TemporaryDirectory]) -> None:
        npz_path, tmp_dir = mock_dataset_file
        from ml.features.io import load_supervised_dataset
        ds = load_supervised_dataset(npz_path)
        split = time_aware_train_val_test_split(ds, 0.70, 0.15, 0.15)

        res, model, test_preds = run_single_experiment(
            model_name="Ridge",
            target_name="target_speed_h15",
            split=split,
        )

        assert res.model_name == "Ridge"
        assert res.target_name == "target_speed_h15"
        assert "mae" in res.val_metrics
        assert "mae" in res.test_metrics
        assert len(test_preds) == split.test_size

    def test_run_full_benchmark_suite_mock(
        self, mock_dataset_file: tuple[Path, tempfile.TemporaryDirectory]
    ) -> None:
        npz_path, tmp_dir = mock_dataset_file
        out_reports = Path(tmp_dir.name) / "reports"

        results = run_full_benchmark_suite(
            dataset_path=npz_path,
            output_dir=out_reports,
            models_to_run=["Persistence", "Ridge"],
            targets_to_run=["target_speed_h15", "target_volume_h15"],
        )

        assert len(results) == 4
        assert (out_reports / "experiment_results.csv").exists()
        assert (out_reports / "experiment_results.json").exists()
        assert (out_reports / "model_comparison.md").exists()
        assert (out_reports / "error_analysis.md").exists()
