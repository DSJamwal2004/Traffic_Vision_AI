"""
ml/artifacts/packager.py

Model artifact packaging, serialization with joblib, and model card metadata generation.
"""
from __future__ import annotations

import json
import logging
import platform
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import sklearn

from ml.evaluation.metrics import RegressionMetrics, calculate_regression_metrics
from ml.features.schema import FEATURE_NAMES, TARGET_NAMES
from ml.training.congestion_classifier import DedicatedCongestionClassifier, compute_operational_metrics
from ml.training.models import BaseForecastingModel, HistGradientBoostingModel, RandomForestModel
from ml.training.split import ChronologicalSplit

logger = logging.getLogger(__name__)


@dataclass
class ModelCardMetadata:
    model_name: str
    model_version: str
    target_name: str
    target_type: str
    horizon_minutes: int
    algorithm: str
    hyperparameters: dict[str, Any]
    feature_schema_version: str
    feature_names: list[str]
    dataset_name: str
    train_period: tuple[str, str]
    val_period: tuple[str, str]
    test_period: tuple[str, str]
    train_samples: int
    val_samples: int
    test_samples: int
    validation_metrics: dict[str, float]
    test_metrics: dict[str, float]
    training_time_sec: float
    inference_latency_ms_per_1k: float
    software_versions: dict[str, str]
    created_at: str

    def to_json(self, out_path: Path | str) -> None:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2)


def package_and_save_model(
    model_obj: Any,
    metadata: ModelCardMetadata,
    artifacts_dir: Path | str = "ml/artifacts",
) -> tuple[Path, Path]:
    """
    Serialize model using joblib and write companion JSON model card metadata.
    """
    art_dir = Path(artifacts_dir)
    art_dir.mkdir(parents=True, exist_ok=True)

    base_name = f"{metadata.model_name}_{metadata.model_version}"
    model_file = art_dir / f"{base_name}.joblib"
    card_file = art_dir / f"model_card_{base_name}.json"

    # Save model artifact
    joblib.dump(model_obj, model_file, compress=3)
    logger.info("Saved serialized model artifact: %s", model_file)

    # Save metadata JSON
    metadata.to_json(card_file)
    logger.info("Saved companion model card: %s", card_file)

    return model_file, card_file


def generate_unified_model_card_markdown(
    model_cards: list[ModelCardMetadata],
    out_file: Path | str = "ml/reports/model_card.md",
) -> None:
    """Generate human-readable markdown documentation for all packaged models."""
    lines = [
        "# Traffic Vision AI — Model Card Documentation",
        "",
        "## 1. Model Overview & Purpose",
        "The **Traffic Vision AI Forecasting Suite** provides real-time, leakage-free multi-horizon speed, vehicle-volume, and congestion-level predictions for intelligent traffic monitoring, incident mitigation, and transit dispatch.",
        "",
        "## 2. Intended Domain & Use Cases",
        "* **Primary Application**: Multi-horizon arterial and freeway speed/flow forecasting (15, 30, and 60 minutes ahead).",
        "* **Downstream Consumer**: Autonomous congestion alert evaluation and routing recommendations in the Traffic Vision AI backend.",
        "* **Target Hardware**: Microservices running containerized inference engines.",
        "",
        "## 3. Packaged Model Artifacts Summary",
        "",
        "| Artifact Name | Target | Horizon | Algorithm | Val MAE / F1 | Test MAE / F1 | Test R² | Latency |",
        "| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: |",
    ]

    for mc in model_cards:
        if mc.target_type == "congestion":
            val_score = f"F1: {mc.validation_metrics.get('macro_f1', 0):.2f}%"
            test_score = f"F1: {mc.test_metrics.get('macro_f1', 0):.2f}%"
            r2_str = "N/A"
        else:
            val_score = f"MAE: {mc.validation_metrics.get('mae', 0):.2f}"
            test_score = f"MAE: {mc.test_metrics.get('mae', 0):.2f}"
            r2_str = f"{mc.test_metrics.get('r2', 0):.4f}"

        lines.append(
            f"| `{mc.model_name}_{mc.model_version}.joblib` | `{mc.target_name}` | {mc.horizon_minutes}m | {mc.algorithm} | {val_score} | {test_score} | {r2_str} | {mc.inference_latency_ms_per_1k:.2f}ms/1k |"
        )

    lines.extend([
        "",
        "## 4. Training & Data Lineage",
        "* **Benchmark Dataset**: Caltrans Performance Measurement System (PeMS08, District 8 San Bernardino).",
        "* **Training Window**: 2016-07-01 to 2016-08-13 (2,122,110 time-ordered samples).",
        "* **Validation Window**: 2016-08-13 to 2016-08-22 (454,580 samples).",
        "* **Holdout Test Window**: 2016-08-22 to 2016-08-31 (454,920 samples).",
        "* **Feature Protocol**: 44 strictly causal time-series features (zero backward temporal leakage).",
        "",
        "## 5. Ethical & Operational Limitations",
        "* **Rare Event Degradation**: Extreme standstill events (< 25 km/h) are heavily minority (< 0.15% of observations); dedicated balanced classifiers are recommended over naive regression thresholds.",
        "* **Geographic Specificity**: Caltrans PeMS08 models are optimized for multi-lane freeway topologies. For heterogeneous urban mixed-traffic environments (e.g. Pune dataset), distinct domain-adapted models are required.",
        "* **Horizon Decay**: Predictability decays beyond 60 minutes as exogenous weather/accident events dominate over autoregressive traffic momentum.",
    ])

    out_p = Path(out_file)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with open(out_p, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    logger.info("Saved %s", out_p)
