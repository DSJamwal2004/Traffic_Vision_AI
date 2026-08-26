"""
ml/evaluation package.

Provides regression metrics, classification evaluation, and error analysis.
"""
from ml.evaluation.metrics import (
    CONGESTION_CLASSES,
    SPEED_THRESHOLDS,
    CongestionClassificationReport,
    CongestionClassMetric,
    RegressionMetrics,
    calculate_congestion_classification_metrics,
    calculate_regression_metrics,
    speed_to_congestion_class,
)

__all__ = [
    "CONGESTION_CLASSES",
    "SPEED_THRESHOLDS",
    "CongestionClassificationReport",
    "CongestionClassMetric",
    "RegressionMetrics",
    "calculate_congestion_classification_metrics",
    "calculate_regression_metrics",
    "speed_to_congestion_class",
]
