"""
ml/training/pune_runner.py

Experiment runner for Indian Heterogeneous Traffic Flow Forecasting (Pune dataset).
Evaluates Persistence, Historical Session Profile, Ridge, Random Forest, and HistGBDT models
across 15-minute and 30-minute total flow targets and heterogeneous vehicle classes.
"""
from __future__ import annotations

import csv
import logging
import time
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge

from ml.evaluation.metrics import (
    calculate_regression_metrics,
)
from ml.features.pune_schema import PUNE_FEATURE_NAMES, PUNE_TARGET_NAMES

logger = logging.getLogger(__name__)


@dataclass
class PuneExperimentResult:
    dataset: str
    target: str
    horizon_minutes: int
    model_name: str
    train_mae: float
    train_rmse: float
    train_r2: float
    train_wape: float
    val_mae: float
    val_rmse: float
    val_r2: float
    val_wape: float
    test_mae: float
    test_rmse: float
    test_r2: float
    test_wape: float
    train_time_sec: float
    eval_time_sec: float


class PuneSessionProfileBaseline:
    """Historical profile baseline grouped by (approach_id, direction_id, session_minute)."""

    def __init__(self) -> None:
        self.profile: dict[tuple[float, float, float], float] = {}
        self.global_mean: float = 0.0

    def fit(self, X: np.ndarray, y: np.ndarray) -> None:
        grouped: dict[tuple[float, float, float], list[float]] = defaultdict(list)
        for i in range(len(X)):
            # feature indices: 0: approach_id, 1: direction_id, 27: session_minute
            key = (float(X[i, 0]), float(X[i, 1]), float(X[i, 27]))
            grouped[key].append(float(y[i]))

        self.profile = {k: float(np.mean(vals)) for k, vals in grouped.items()}
        self.global_mean = float(np.mean(y)) if len(y) > 0 else 0.0

    def predict(self, X: np.ndarray) -> np.ndarray:
        preds = np.empty(len(X), dtype=np.float64)
        for i in range(len(X)):
            key = (float(X[i, 0]), float(X[i, 1]), float(X[i, 27]))
            preds[i] = self.profile.get(key, self.global_mean)
        return preds


class PunePersistenceBaseline:
    """Predicts latest observed value at t0."""

    def __init__(self, feature_idx: int = 2) -> None:
        self.feature_idx = feature_idx

    def fit(self, X: np.ndarray, y: np.ndarray) -> None:
        pass

    def predict(self, X: np.ndarray) -> np.ndarray:
        return X[:, self.feature_idx].copy()


def run_pune_experiments(
    npz_path: Path | str = "ml/data/processed/pune_supervised.npz",
    out_csv_path: Path | str = "ml/reports/pune_experiment_results.csv",
) -> list[PuneExperimentResult]:
    """Execute benchmarking experiments across all targets and models for Pune dataset."""
    data = np.load(npz_path)
    X = data["X"]
    Y = data["Y"]
    train_idx = data["train_indices"]
    val_idx = data["val_indices"]
    test_idx = data["test_indices"]

    X_train, Y_train = X[train_idx], Y[train_idx]
    X_val, Y_val = X[val_idx], Y[val_idx]
    X_test, Y_test = X[test_idx], Y[test_idx]

    logger.info(
        "Loaded Pune dataset: Train=%d, Val=%d, Test=%d, Features=%d",
        len(X_train), len(X_val), len(X_test), X.shape[1],
    )

    # Feature index for persistence per target:
    # 0: target_total_flow_h15 -> t0_total (idx 2)
    # 1: target_total_flow_h30 -> t0_total (idx 2)
    # 2: target_motorbike_flow_h15 -> t0_mb (idx 7)
    # 3: target_car_flow_h15 -> t0_car (idx 10)
    # 4: target_bus_flow_h15 -> t0_bus (idx 15)
    # 5: target_truck_flow_h15 -> t0_truck (idx 13)
    target_persistence_feat_map = {
        0: 2,
        1: 2,
        2: 7,
        3: 10,
        4: 15,
        5: 13,
    }

    target_horizon_map = {
        "target_total_flow_h15": 15,
        "target_total_flow_h30": 30,
        "target_motorbike_flow_h15": 15,
        "target_car_flow_h15": 15,
        "target_bus_flow_h15": 15,
        "target_truck_flow_h15": 15,
    }

    results: list[PuneExperimentResult] = []

    for t_idx, target_name in enumerate(PUNE_TARGET_NAMES):
        horizon = target_horizon_map[target_name]
        y_train = Y_train[:, t_idx]
        y_val = Y_val[:, t_idx]
        y_test = Y_test[:, t_idx]

        models: dict[str, Any] = {
            "Persistence": PunePersistenceBaseline(feature_idx=target_persistence_feat_map[t_idx]),
            "SessionProfile": PuneSessionProfileBaseline(),
            "Ridge": Ridge(alpha=1.0),
            "RandomForest": RandomForestRegressor(n_estimators=100, max_depth=10, max_features="sqrt", random_state=42, n_jobs=-1),
            "HistGradientBoosting": HistGradientBoostingRegressor(max_iter=100, max_depth=8, min_samples_leaf=10, random_state=42),
        }

        for model_name, model in models.items():
            t0 = time.perf_counter()
            model.fit(X_train, y_train)
            train_time = time.perf_counter() - t0

            t_eval_0 = time.perf_counter()
            pred_train = np.maximum(0.0, model.predict(X_train))
            pred_val = np.maximum(0.0, model.predict(X_val))
            pred_test = np.maximum(0.0, model.predict(X_test))
            eval_time = time.perf_counter() - t_eval_0

            m_train = calculate_regression_metrics(y_train, pred_train)
            m_val = calculate_regression_metrics(y_val, pred_val)
            m_test = calculate_regression_metrics(y_test, pred_test)

            res = PuneExperimentResult(
                dataset="Pune_Heterogeneous",
                target=target_name,
                horizon_minutes=horizon,
                model_name=model_name,
                train_mae=m_train.mae,
                train_rmse=m_train.rmse,
                train_r2=m_train.r2,
                train_wape=m_train.wape,
                val_mae=m_val.mae,
                val_rmse=m_val.rmse,
                val_r2=m_val.r2,
                val_wape=m_val.wape,
                test_mae=m_test.mae,
                test_rmse=m_test.rmse,
                test_r2=m_test.r2,
                test_wape=m_test.wape,
                train_time_sec=train_time,
                eval_time_sec=eval_time,
            )
            results.append(res)
            logger.info(
                "[%s | %s (%dm)] Test MAE: %.2f | RMSE: %.2f | R²: %.4f | WAPE: %.2f%%",
                target_name, model_name, horizon, m_test.mae, m_test.rmse, m_test.r2, m_test.wape * 100,
            )

    # Save to CSV
    out_p = Path(out_csv_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with open(out_p, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[f.name for f in PuneExperimentResult.__dataclass_fields__.values()])
        writer.writeheader()
        for r in results:
            writer.writerow(asdict(r))

    logger.info("Saved Pune experiment results to %s (%d runs).", out_p, len(results))
    return results
