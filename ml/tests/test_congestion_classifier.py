"""
ml/tests/test_congestion_classifier.py

Unit tests for DedicatedCongestionClassifier and operational alert metrics.
"""
from __future__ import annotations

import numpy as np
import pytest

from ml.evaluation.metrics import (
    CONGESTION_CLASSES,
    CongestionClassificationReport,
    CongestionClassMetric,
)
from ml.training.congestion_classifier import (
    DedicatedCongestionClassifier,
    compute_operational_metrics,
)


class TestCongestionClassifier:
    def test_classifier_fit_and_predict_shapes(self) -> None:
        N, F = 100, 44
        X = np.random.uniform(10.0, 100.0, (N, F)).astype(np.float32)
        speeds = np.random.choice([15.0, 35.0, 65.0, 90.0], size=N)

        clf = DedicatedCongestionClassifier(algorithm="hist_gbdt", max_iter=10, class_weight="balanced")
        clf.fit(X, speeds)

        preds = clf.predict(X)
        assert len(preds) == N
        assert all(p in CONGESTION_CLASSES for p in preds)

        probs = clf.predict_proba(X)
        assert probs.shape == (N, len(CONGESTION_CLASSES))
        np.testing.assert_allclose(probs.sum(axis=1), 1.0, atol=1e-5)

    def test_compute_operational_metrics_exact_values(self) -> None:
        # Construct deterministic confusion matrix:
        # [FREE_FLOW, MODERATE, HEAVY, STANDSTILL]
        # Actual HEAVY = 10, Actual STANDSTILL = 5 -> Total Congested = 15
        # Correctly detected congested: HEAVY(8) + STANDSTILL(4) = 12 -> Detection Rate = 12/15 = 80.0%
        # Actual Normal = 100 -> False Alarms (pred Heavy/Standstill when Normal) = 2 -> FAR = 2%
        cm = [
            [90, 8, 2, 0],   # FREE_FLOW (100 total, 2 false alarms)
            [5, 45, 0, 0],   # MODERATE (50 total, 0 false alarms)
            [1, 1, 8, 0],    # HEAVY (10 total, 8 correctly predicted heavy)
            [0, 1, 0, 4],    # STANDSTILL (5 total, 4 correctly predicted standstill)
        ]

        per_class = {
            "FREE_FLOW": CongestionClassMetric(precision=0.9375, recall=0.90, f1=0.918, support=100),
            "MODERATE": CongestionClassMetric(precision=0.818, recall=0.90, f1=0.857, support=50),
            "HEAVY": CongestionClassMetric(precision=0.80, recall=0.80, f1=0.80, support=10),
            "STANDSTILL": CongestionClassMetric(precision=1.0, recall=0.80, f1=0.889, support=5),
        }

        report = CongestionClassificationReport(
            accuracy=0.897,
            macro_precision=0.889,
            macro_recall=0.85,
            macro_f1=0.866,
            per_class=per_class,
            confusion_matrix=cm,
            class_labels=CONGESTION_CLASSES,
        )

        op = compute_operational_metrics(report)
        assert op.congestion_detection_rate == pytest.approx(12.0 / 15.0)  # 80.0%
        assert op.false_alarm_rate == pytest.approx(2.0 / 150.0)
        assert op.heavy_recall == pytest.approx(0.80)
        assert op.standstill_recall == pytest.approx(0.80)
