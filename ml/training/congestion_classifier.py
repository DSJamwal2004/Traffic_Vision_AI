"""
ml/training/congestion_classifier.py

Dedicated multi-class congestion classification models for Traffic Vision AI.
Implements balanced class weighting, congestion detection rate, and false alarm rate evaluation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.utils.class_weight import compute_sample_weight

from ml.evaluation.metrics import (
    CONGESTION_CLASSES,
    SPEED_THRESHOLDS,
    CongestionClassificationReport,
    evaluate_congestion_classification,
    speed_to_congestion_class,
)
from ml.training.split import ChronologicalSplit


@dataclass(frozen=True)
class OperationalCongestionMetrics:
    """Operational metrics for traffic management dispatch and alert systems."""
    congestion_detection_rate: float  # Recall on (HEAVY + STANDSTILL)
    false_alarm_rate: float           # False positives predicting HEAVY/STANDSTILL when normal
    heavy_recall: float
    standstill_recall: float
    macro_f1: float
    accuracy: float

    def to_dict(self) -> dict[str, float]:
        return {
            "congestion_detection_rate": round(self.congestion_detection_rate * 100.0, 2),
            "false_alarm_rate": round(self.false_alarm_rate * 100.0, 2),
            "heavy_recall": round(self.heavy_recall * 100.0, 2),
            "standstill_recall": round(self.standstill_recall * 100.0, 2),
            "macro_f1": round(self.macro_f1 * 100.0, 2),
            "accuracy": round(self.accuracy * 100.0, 2),
        }


def compute_operational_metrics(
    report: CongestionClassificationReport,
) -> OperationalCongestionMetrics:
    """
    Compute operational alert metrics from a CongestionClassificationReport.
    """
    cm = np.array(report.confusion_matrix)  # shape (4, 4), order: [FREE_FLOW, MODERATE, HEAVY, STANDSTILL]
    # Indices: 0=FREE_FLOW, 1=MODERATE, 2=HEAVY, 3=STANDSTILL

    actual_congested = cm[2, :].sum() + cm[3, :].sum()  # HEAVY + STANDSTILL actuals
    correctly_detected_congested = cm[2, 2] + cm[2, 3] + cm[3, 2] + cm[3, 3]

    detection_rate = (correctly_detected_congested / actual_congested) if actual_congested > 0 else 0.0

    actual_normal = cm[0, :].sum() + cm[1, :].sum()  # FREE_FLOW + MODERATE actuals
    false_alarms = cm[0, 2] + cm[0, 3] + cm[1, 2] + cm[1, 3]  # predicted HEAVY/STANDSTILL when normal

    false_alarm_rate = (false_alarms / actual_normal) if actual_normal > 0 else 0.0

    heavy_rec = report.per_class["HEAVY"].recall
    standstill_rec = report.per_class["STANDSTILL"].recall

    return OperationalCongestionMetrics(
        congestion_detection_rate=detection_rate,
        false_alarm_rate=false_alarm_rate,
        heavy_recall=heavy_rec,
        standstill_recall=standstill_rec,
        macro_f1=report.macro_f1,
        accuracy=report.accuracy,
    )


class DedicatedCongestionClassifier:
    """
    Dedicated GBDT classifier trained to forecast discrete congestion levels 15 minutes ahead.
    Uses balanced sample weighting to prevent the 95.8% Free-Flow class from drowning out
    critical safety alerts (Heavy & Standstill).
    """

    def __init__(
        self,
        algorithm: str = "hist_gbdt",
        max_iter: int = 100,
        learning_rate: float = 0.1,
        max_leaf_nodes: int = 31,
        random_state: int = 42,
        class_weight: str | None = "balanced",
    ) -> None:
        self.algorithm = algorithm
        self.max_iter = max_iter
        self.learning_rate = learning_rate
        self.max_leaf_nodes = max_leaf_nodes
        self.random_state = random_state
        self.class_weight = class_weight

        if algorithm == "hist_gbdt":
            self.model = HistGradientBoostingClassifier(
                max_iter=max_iter,
                learning_rate=learning_rate,
                max_leaf_nodes=max_leaf_nodes,
                class_weight=class_weight,
                random_state=random_state,
            )
        elif algorithm == "random_forest":
            self.model = RandomForestClassifier(
                n_estimators=50,
                max_depth=16,
                max_features="sqrt",
                class_weight=class_weight,
                random_state=random_state,
                n_jobs=-1,
            )
        else:
            raise ValueError(f"Unknown classifier algorithm: {algorithm}")

        self.class_to_idx = {c: i for i, c in enumerate(CONGESTION_CLASSES)}
        self.idx_to_class = {i: c for i, c in enumerate(CONGESTION_CLASSES)}

    def speed_to_class_indices(self, speeds: np.ndarray) -> np.ndarray:
        classes = [speed_to_congestion_class(s) for s in speeds]
        return np.array([self.class_to_idx[c] for c in classes], dtype=int)

    def fit(self, X_train: np.ndarray, y_train_speeds: np.ndarray) -> DedicatedCongestionClassifier:
        y_train_classes = self.speed_to_class_indices(y_train_speeds)
        self.model.fit(X_train, y_train_classes)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        pred_indices = self.model.predict(X)
        return np.array([self.idx_to_class[i] for i in pred_indices])

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict_proba(X)

    @property
    def n_features_in_(self) -> int:
        return self.model.n_features_in_
