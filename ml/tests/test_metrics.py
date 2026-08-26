"""
ml/tests/test_metrics.py

Unit tests for regression metrics (MAE, RMSE, R², WAPE) and derived congestion classification.
"""
from __future__ import annotations

import numpy as np
import pytest

from ml.evaluation.metrics import (
    calculate_congestion_classification_metrics,
    calculate_regression_metrics,
    speed_to_congestion_class,
)


class TestMetrics:
    def test_perfect_prediction_metrics(self) -> None:
        y_true = np.array([10.0, 20.0, 30.0, 40.0])
        y_pred = np.array([10.0, 20.0, 30.0, 40.0])

        metrics = calculate_regression_metrics(y_true, y_pred)
        assert metrics.mae == pytest.approx(0.0)
        assert metrics.rmse == pytest.approx(0.0)
        assert metrics.r2 == pytest.approx(1.0)
        assert metrics.wape == pytest.approx(0.0)

    def test_known_error_metrics(self) -> None:
        # Errors: [2, 2, 2, 2] -> MAE = 2, RMSE = 2, sum_y = 100, sum_err = 8 -> WAPE = 8%
        y_true = np.array([10.0, 20.0, 30.0, 40.0])
        y_pred = np.array([12.0, 22.0, 32.0, 42.0])

        metrics = calculate_regression_metrics(y_true, y_pred)
        assert metrics.mae == pytest.approx(2.0)
        assert metrics.rmse == pytest.approx(2.0)
        assert metrics.wape == pytest.approx(8.0)

    def test_speed_to_congestion_thresholds(self) -> None:
        assert speed_to_congestion_class(100.0) == "FREE_FLOW"
        assert speed_to_congestion_class(80.0) == "FREE_FLOW"
        assert speed_to_congestion_class(65.0) == "MODERATE"
        assert speed_to_congestion_class(50.0) == "MODERATE"
        assert speed_to_congestion_class(35.0) == "HEAVY"
        assert speed_to_congestion_class(25.0) == "HEAVY"
        assert speed_to_congestion_class(15.0) == "STANDSTILL"

    def test_congestion_classification_report(self) -> None:
        y_true = np.array([90.0, 65.0, 35.0, 15.0])
        y_pred = np.array([95.0, 70.0, 30.0, 10.0])  # Identical classes

        report = calculate_congestion_classification_metrics(y_true, y_pred)
        assert report.accuracy == pytest.approx(1.0)
        assert report.macro_f1 == pytest.approx(1.0)
        assert report.per_class["FREE_FLOW"].precision == pytest.approx(1.0)
