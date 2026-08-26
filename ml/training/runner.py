"""
ml/training/runner.py

Experiment runner and evaluation registry for Traffic Vision AI forecasting models.
Executes time-aware model training, evaluation, benchmark comparisons, and error analysis.
"""
from __future__ import annotations

import csv
import json
import logging
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from ml.evaluation.metrics import (
    RegressionMetrics,
    calculate_congestion_classification_metrics,
    calculate_regression_metrics,
)
from ml.features.builder import SupervisedDataset
from ml.features.io import load_supervised_dataset
from ml.features.schema import TARGET_NAMES
from ml.training.models import (
    BaseForecastingModel,
    HistGradientBoostingModel,
    PersistenceModel,
    RandomForestModel,
    RidgeModel,
    SeasonalProfileModel,
)
from ml.training.split import ChronologicalSplit, time_aware_train_val_test_split

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


@dataclass
class ExperimentResult:
    experiment_id: str
    model_name: str
    target_name: str
    horizon_minutes: int
    target_type: str  # 'speed' or 'volume'
    train_metrics: dict[str, float]
    val_metrics: dict[str, float]
    test_metrics: dict[str, float]
    train_time_sec: float
    inference_time_ms_per_1k: float
    hyperparameters: dict[str, Any]


def run_single_experiment(
    model_name: str,
    target_name: str,
    split: ChronologicalSplit,
    train_subsample: int | None = None,
    random_state: int = 42,
) -> tuple[ExperimentResult, BaseForecastingModel, np.ndarray]:
    """
    Run train/val/test evaluation for a single model and target.
    """
    target_idx = TARGET_NAMES.index(target_name)
    target_type = "speed" if "speed" in target_name else "volume"
    horizon_min = int(target_name.split("_h")[-1])

    y_train = split.y_train[:, target_idx]
    y_val = split.y_val[:, target_idx]
    y_test = split.y_test[:, target_idx]

    X_tr = split.X_train
    y_tr = y_train
    if train_subsample is not None and train_subsample < len(X_tr):
        # Sample uniformly along time
        indices = np.linspace(0, len(X_tr) - 1, train_subsample, dtype=int)
        X_tr = X_tr[indices]
        y_tr = y_tr[indices]

    # Instantiate model
    hyperparams: dict[str, Any] = {}
    if model_name == "Persistence":
        model = PersistenceModel(target_type=target_type)
    elif model_name == "SeasonalProfile":
        model = SeasonalProfileModel()
    elif model_name == "Ridge":
        hyperparams = {"alpha": 1.0}
        model = RidgeModel(alpha=1.0)
    elif model_name == "RandomForest":
        hyperparams = {"n_estimators": 50, "max_depth": 16, "max_features": "sqrt", "random_state": random_state}
        model = RandomForestModel(**hyperparams)
    elif model_name == "HistGradientBoosting":
        hyperparams = {"max_iter": 100, "learning_rate": 0.1, "max_leaf_nodes": 31, "min_samples_leaf": 20, "random_state": random_state}
        model = HistGradientBoostingModel(**hyperparams)
    else:
        raise ValueError(f"Unknown model name: {model_name}")

    # Train
    t0 = time.perf_counter()
    model.fit(X_tr, y_tr)
    train_time = time.perf_counter() - t0

    # Predictions
    preds_train = model.predict(X_tr)
    preds_val = model.predict(split.X_val)

    # Benchmark inference latency on test set
    t_inf_0 = time.perf_counter()
    preds_test = model.predict(split.X_test)
    t_inf_total = time.perf_counter() - t_inf_0
    ms_per_1k = (t_inf_total / len(split.X_test)) * 1000.0 * 1000.0

    # Compute metrics
    m_train = calculate_regression_metrics(y_tr, preds_train)
    m_val = calculate_regression_metrics(y_val, preds_val)
    m_test = calculate_regression_metrics(y_test, preds_test)

    exp_id = f"{model_name.lower()}_{target_name}"
    res = ExperimentResult(
        experiment_id=exp_id,
        model_name=model_name,
        target_name=target_name,
        horizon_minutes=horizon_min,
        target_type=target_type,
        train_metrics=m_train.to_dict(),
        val_metrics=m_val.to_dict(),
        test_metrics=m_test.to_dict(),
        train_time_sec=round(train_time, 2),
        inference_time_ms_per_1k=round(ms_per_1k, 3),
        hyperparameters=hyperparams,
    )

    return res, model, preds_test


def run_full_benchmark_suite(
    dataset_path: Path | str = "ml/data/processed/pems08_supervised.npz",
    output_dir: Path | str = "ml/reports",
    train_subsample: int | None = None,
    models_to_run: Sequence[str] = ("Persistence", "SeasonalProfile", "Ridge", "RandomForest", "HistGradientBoosting"),
    targets_to_run: Sequence[str] = tuple(TARGET_NAMES),
) -> list[ExperimentResult]:
    """
    Run all combinations of models and targets and generate benchmark reports.
    """
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Loading supervised dataset from %s", dataset_path)
    dataset = load_supervised_dataset(dataset_path)

    logger.info("Performing chronological train (70%) / val (15%) / test (15%) split...")
    split = time_aware_train_val_test_split(dataset, 0.70, 0.15, 0.15)
    logger.info(
        "Split complete: Train=%d samples (%s to %s), Val=%d samples (%s to %s), Test=%d samples (%s to %s)",
        split.train_size, split.train_date_range[0], split.train_date_range[1],
        split.val_size, split.val_date_range[0], split.val_date_range[1],
        split.test_size, split.test_date_range[0], split.test_date_range[1],
    )

    results: list[ExperimentResult] = []
    test_predictions: dict[str, np.ndarray] = {}

    for target in targets_to_run:
        for model_name in models_to_run:
            logger.info("--> Running: Model=%s | Target=%s", model_name, target)
            res, trained_model, preds_test = run_single_experiment(
                model_name=model_name,
                target_name=target,
                split=split,
                train_subsample=train_subsample,
            )
            results.append(res)
            test_predictions[f"{model_name}_{target}"] = preds_test

            logger.info(
                "    Result: Val MAE=%.2f, Val RMSE=%.2f, Val WAPE=%.2f%% | Test MAE=%.2f, Test R2=%.4f (Train: %.2fs)",
                res.val_metrics["mae"], res.val_metrics["rmse"], res.val_metrics["wape"],
                res.test_metrics["mae"], res.test_metrics["r2"], res.train_time_sec,
            )

    # 1. Export experiment_results.csv
    csv_file = out_dir / "experiment_results.csv"
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "experiment_id", "model", "target", "horizon_min", "target_type",
            "train_mae", "train_rmse", "train_r2", "train_wape",
            "val_mae", "val_rmse", "val_r2", "val_wape",
            "test_mae", "test_rmse", "test_r2", "test_wape",
            "train_time_sec", "inference_time_ms_per_1k"
        ])
        for r in results:
            writer.writerow([
                r.experiment_id, r.model_name, r.target_name, r.horizon_minutes, r.target_type,
                r.train_metrics["mae"], r.train_metrics["rmse"], r.train_metrics["r2"], r.train_metrics["wape"],
                r.val_metrics["mae"], r.val_metrics["rmse"], r.val_metrics["r2"], r.val_metrics["wape"],
                r.test_metrics["mae"], r.test_metrics["rmse"], r.test_metrics["r2"], r.test_metrics["wape"],
                r.train_time_sec, r.inference_time_ms_per_1k,
            ])
    logger.info("Saved %s", csv_file)

    # 2. Export experiment_results.json
    json_file = out_dir / "experiment_results.json"
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in results], f, indent=2)
    logger.info("Saved %s", json_file)

    # 3. Generate model_comparison.md
    generate_model_comparison_report(results, out_dir / "model_comparison.md")

    # 4. Generate error_analysis.md
    generate_error_analysis_report(split, results, test_predictions, out_dir / "error_analysis.md")

    return results


def generate_model_comparison_report(results: list[ExperimentResult], out_file: Path) -> None:
    """Generate markdown table comparing model performances across horizons."""
    lines = [
        "# Traffic Vision AI — Model Comparison Benchmark Report",
        "",
        "## 1. Experimental Overview",
        "* **Dataset**: Caltrans PeMS08 Supervised Dataset",
        "* **Split Protocol**: Chronological 70% Train / 15% Validation / 15% Test",
        "* **Evaluation Strategy**: Model selection strictly based on **Validation Set**; **Test Set** reported for final generalization.",
        "",
        "## 2. Speed Forecasting Comparison (km/h)",
        "",
        "| Model | Horizon | Val MAE | Val RMSE | Val R² | Val WAPE | Test MAE | Test RMSE | Test R² | Test WAPE | Train Time (s) | Inf Latency (ms/1k) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    speed_results = [r for r in results if r.target_type == "speed"]
    for r in sorted(speed_results, key=lambda x: (x.horizon_minutes, x.val_metrics["mae"])):
        lines.append(
            f"| **{r.model_name}** | {r.horizon_minutes}m | {r.val_metrics['mae']:.2f} | {r.val_metrics['rmse']:.2f} | {r.val_metrics['r2']:.4f} | {r.val_metrics['wape']:.2f}% | {r.test_metrics['mae']:.2f} | {r.test_metrics['rmse']:.2f} | {r.test_metrics['r2']:.4f} | {r.test_metrics['wape']:.2f}% | {r.train_time_sec:.2f}s | {r.inference_time_ms_per_1k:.2f}ms |"
        )

    lines.extend([
        "",
        "## 3. Volume Flow Forecasting Comparison (Vehicles / 5-min)",
        "",
        "| Model | Horizon | Val MAE | Val RMSE | Val R² | Val WAPE | Test MAE | Test RMSE | Test R² | Test WAPE | Train Time (s) | Inf Latency (ms/1k) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])

    vol_results = [r for r in results if r.target_type == "volume"]
    for r in sorted(vol_results, key=lambda x: (x.horizon_minutes, x.val_metrics["mae"])):
        lines.append(
            f"| **{r.model_name}** | {r.horizon_minutes}m | {r.val_metrics['mae']:.2f} | {r.val_metrics['rmse']:.2f} | {r.val_metrics['r2']:.4f} | {r.val_metrics['wape']:.2f}% | {r.test_metrics['mae']:.2f} | {r.test_metrics['rmse']:.2f} | {r.test_metrics['r2']:.4f} | {r.test_metrics['wape']:.2f}% | {r.train_time_sec:.2f}s | {r.inference_time_ms_per_1k:.2f}ms |"
        )

    with open(out_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    logger.info("Saved %s", out_file)


def generate_error_analysis_report(
    split: ChronologicalSplit,
    results: list[ExperimentResult],
    test_predictions: dict[str, np.ndarray],
    out_file: Path,
) -> None:
    """Perform detailed error analysis across horizons, traffic regimes, and congestion levels."""
    # Find best speed model on validation set for 15m and 60m
    speed_15m_res = [r for r in results if r.target_name == "target_speed_h15"]
    best_speed_15m = min(speed_15m_res, key=lambda x: x.val_metrics["mae"])

    y_test_speed_15 = split.y_test[:, TARGET_NAMES.index("target_speed_h15")]
    best_preds_speed_15 = test_predictions[f"{best_speed_15m.model_name}_target_speed_h15"]

    # Congestion evaluation
    cong_report = calculate_congestion_classification_metrics(y_test_speed_15, best_preds_speed_15)

    # Traffic Regime Error Breakdown
    # Free-Flow: actual >= 80, Moderate: 50 <= actual < 80, Heavy: 25 <= actual < 50, Standstill: actual < 25
    regimes = {
        "Free Flow (>= 80 km/h)": y_test_speed_15 >= 80.0,
        "Moderate Congestion (50-80 km/h)": (y_test_speed_15 >= 50.0) & (y_test_speed_15 < 80.0),
        "Heavy Congestion (25-50 km/h)": (y_test_speed_15 >= 25.0) & (y_test_speed_15 < 50.0),
        "Standstill (< 25 km/h)": y_test_speed_15 < 25.0,
    }

    lines = [
        "# Traffic Vision AI — Error Analysis & Regime Evaluation",
        "",
        "## 1. Horizon Degradation Analysis",
        "Forecast accuracy degrades predictably as the prediction horizon extends into the future:",
        "",
        "| Horizon | Best Model | Test MAE (km/h) | Test RMSE (km/h) | Test WAPE (%) | Test R² |",
        "| :---: | :--- | :---: | :---: | :---: | :---: |",
    ]

    for h in [15, 30, 60]:
        h_res = [r for r in results if r.target_name == f"target_speed_h{h}"]
        if h_res:
            best_h = min(h_res, key=lambda x: x.val_metrics["mae"])
            lines.append(
                f"| **{h}m** | {best_h.model_name} | {best_h.test_metrics['mae']:.2f} | {best_h.test_metrics['rmse']:.2f} | {best_h.test_metrics['wape']:.2f}% | {best_h.test_metrics['r2']:.4f} |"
            )

    lines.extend([
        "",
        "## 2. Speed Error Breakdown by Traffic Regime (15m Horizon)",
        "",
        "| Traffic Regime | Sample Count | Support (%) | Regime MAE (km/h) | Regime RMSE (km/h) | Regime WAPE (%) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])

    for regime_name, mask in regimes.items():
        if np.any(mask):
            m_reg = calculate_regression_metrics(y_test_speed_15[mask], best_preds_speed_15[mask])
            supp = np.sum(mask)
            pct = supp / len(y_test_speed_15) * 100.0
            lines.append(
                f"| **{regime_name}** | {supp:,} | {pct:.1f}% | {m_reg.mae:.2f} | {m_reg.rmse:.2f} | {m_reg.wape:.2f}% |"
            )

    lines.extend([
        "",
        "## 3. Derived Congestion Classification Performance (15m Forecast)",
        "",
        f"* **Overall Classification Accuracy**: **{cong_report.accuracy * 100.0:.2f}%**",
        f"* **Macro Precision**: **{cong_report.macro_precision * 100.0:.2f}%**",
        f"* **Macro Recall**: **{cong_report.macro_recall * 100.0:.2f}%**",
        f"* **Macro F1-Score**: **{cong_report.macro_f1 * 100.0:.2f}%**",
        "",
        "### Per-Class Metrics Table",
        "",
        "| Congestion Class | Precision | Recall | F1-Score | Support (Samples) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ])

    for c_name, c_m in cong_report.per_class.items():
        lines.append(
            f"| **{c_name}** | {c_m.precision * 100.0:.2f}% | {c_m.recall * 100.0:.2f}% | {c_m.f1 * 100.0:.2f}% | {c_m.support:,} |"
        )

    lines.extend([
        "",
        "### Confusion Matrix (Actual Rows vs. Predicted Columns)",
        "",
        f"| Actual \\ Predicted | {' | '.join(cong_report.class_labels)} |",
        f"| :--- | {' | '.join([':---:'] * len(cong_report.class_labels))} |",
    ])

    for i, actual_label in enumerate(cong_report.class_labels):
        row_str = " | ".join(f"{cong_report.confusion_matrix[i][j]:,}" for j in range(len(cong_report.class_labels)))
        lines.append(f"| **{actual_label}** | {row_str} |")

    with open(out_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    logger.info("Saved %s", out_file)
