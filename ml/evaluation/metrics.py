"""
ml/evaluation/metrics.py

Evaluation metrics for traffic speed and volume regression and derived congestion classification.
Implements MAE, RMSE, R², WAPE, and multi-class congestion classification metrics.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Sequence

import numpy as np

CONGESTION_CLASSES = ["FREE_FLOW", "MODERATE", "HEAVY", "STANDSTILL"]

SPEED_THRESHOLDS = {
    "free_flow_min": 80.0,
    "moderate_min": 50.0,
    "heavy_min": 25.0,
}


@dataclass(frozen=True)
class RegressionMetrics:
    """Standard evaluation metrics for traffic forecasting."""
    mae: float
    rmse: float
    r2: float
    wape: float  # Percentage (0-100%)

    def to_dict(self) -> dict[str, float]:
        return {
            "mae": round(self.mae, 3),
            "rmse": round(self.rmse, 3),
            "r2": round(self.r2, 4),
            "wape": round(self.wape, 2),
        }


@dataclass(frozen=True)
class CongestionClassMetric:
    precision: float
    recall: float
    f1: float
    support: int


@dataclass(frozen=True)
class CongestionClassificationReport:
    accuracy: float
    macro_precision: float
    macro_recall: float
    macro_f1: float
    per_class: dict[str, CongestionClassMetric]
    confusion_matrix: list[list[int]] # [Actual][Predicted]
    class_labels: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "accuracy": round(self.accuracy, 4),
            "macro_precision": round(self.macro_precision, 4),
            "macro_recall": round(self.macro_recall, 4),
            "macro_f1": round(self.macro_f1, 4),
            "per_class": {
                k: {
                    "precision": round(v.precision, 4),
                    "recall": round(v.recall, 4),
                    "f1": round(v.f1, 4),
                    "support": v.support,
                }
                for k, v in self.per_class.items()
            },
            "confusion_matrix": self.confusion_matrix,
            "class_labels": self.class_labels,
        }


def calculate_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> RegressionMetrics:
    """
    Calculate MAE, RMSE, R², and WAPE between ground truth and predicted values.
    """
    y_t = np.asarray(y_true, dtype=np.float64).ravel()
    y_p = np.asarray(y_pred, dtype=np.float64).ravel()

    if len(y_t) == 0:
        raise ValueError("Cannot calculate metrics on empty arrays.")

    abs_errors = np.abs(y_t - y_p)
    sq_errors = (y_t - y_p) ** 2

    mae = float(np.mean(abs_errors))
    rmse = float(np.sqrt(np.mean(sq_errors)))

    # R2
    ss_tot = float(np.sum((y_t - np.mean(y_t)) ** 2))
    ss_res = float(np.sum(sq_errors))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-9 else 0.0

    # WAPE = (sum |y - y_hat|) / (sum y) * 100%
    sum_y = float(np.sum(y_t))
    wape = (float(np.sum(abs_errors)) / sum_y * 100.0) if sum_y > 1e-9 else 0.0

    return RegressionMetrics(mae=mae, rmse=rmse, r2=r2, wape=wape)


def speed_to_congestion_class(speed_kmh: float) -> str:
    """Map speed (km/h) to discrete congestion category."""
    if speed_kmh >= SPEED_THRESHOLDS["free_flow_min"]:
        return "FREE_FLOW"
    if speed_kmh >= SPEED_THRESHOLDS["moderate_min"]:
        return "MODERATE"
    if speed_kmh >= SPEED_THRESHOLDS["heavy_min"]:
        return "HEAVY"
    return "STANDSTILL"


def evaluate_congestion_classification(
    actual_speeds: np.ndarray,
    predicted_speeds: np.ndarray,
) -> CongestionClassificationReport:
    """
    Evaluate downstream congestion level classification derived from forecasted speed.
    """
    y_true_speeds = np.asarray(actual_speeds).ravel()
    y_pred_speeds = np.asarray(predicted_speeds).ravel()

    actual_classes = [
        s if isinstance(s, (str, np.str_)) else speed_to_congestion_class(float(s))
        for s in y_true_speeds
    ]
    predicted_classes = [
        s if isinstance(s, (str, np.str_)) else speed_to_congestion_class(float(s))
        for s in y_pred_speeds
    ]

    class_to_idx = {c: i for i, c in enumerate(CONGESTION_CLASSES)}
    K = len(CONGESTION_CLASSES)

    cm = [[0 for _ in range(K)] for _ in range(K)]
    for a_c, p_c in zip(actual_classes, predicted_classes):
        cm[class_to_idx[a_c]][class_to_idx[p_c]] += 1

    total_samples = len(actual_classes)
    correct_samples = sum(cm[i][i] for i in range(K))
    accuracy = correct_samples / total_samples if total_samples > 0 else 0.0

    per_class: dict[str, CongestionClassMetric] = {}
    precisions: list[float] = []
    recalls: list[float] = []
    f1s: list[float] = []

    for i, c_name in enumerate(CONGESTION_CLASSES):
        tp = cm[i][i]
        actual_total = sum(cm[i][j] for j in range(K))  # Support
        pred_total = sum(cm[j][i] for j in range(K))

        prec = (tp / pred_total) if pred_total > 0 else 0.0
        rec = (tp / actual_total) if actual_total > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

        per_class[c_name] = CongestionClassMetric(
            precision=prec,
            recall=rec,
            f1=f1,
            support=actual_total,
        )
        if actual_total > 0:
            precisions.append(prec)
            recalls.append(rec)
            f1s.append(f1)

    macro_p = float(np.mean(precisions)) if precisions else 0.0
    macro_r = float(np.mean(recalls)) if recalls else 0.0
    macro_f1 = float(np.mean(f1s)) if f1s else 0.0

    return CongestionClassificationReport(
        accuracy=accuracy,
        macro_precision=macro_p,
        macro_recall=macro_r,
        macro_f1=macro_f1,
        per_class=per_class,
        confusion_matrix=cm,
        class_labels=CONGESTION_CLASSES,
    )


calculate_congestion_classification_metrics = evaluate_congestion_classification
