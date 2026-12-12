"""
ml/training/package_production.py

Retrain and package the six production speed/volume regressors.

The forests are sized so that one backend worker (the trees plus the API)
fits in 512 MB of RAM: ``min_samples_leaf`` stops the trees from growing a
leaf for every training row. On the PeMS08 holdout this keeps the speed error
unchanged and costs about 1% on volume, while cutting the node count ~3x
(see ``ml/reports/model_size.md``).

The congestion classifier is small and is left as it is.

Usage (from the repository root):
    python -m ml.training.package_production            # retrain and overwrite
    python -m ml.training.package_production --dry-run  # metrics only
"""
from __future__ import annotations

import argparse
import json
import logging
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestRegressor

from ml.evaluation.metrics import calculate_regression_metrics
from ml.features.io import load_supervised_dataset
from ml.features.schema import TARGET_NAMES
from ml.training.split import time_aware_train_val_test_split

logger = logging.getLogger(__name__)

DATASET_PATH = Path("ml/data/processed/pems08_supervised.npz")
ARTIFACTS_DIR = Path("ml/artifacts")
TRAIN_SUBSAMPLE = 300_000
RANDOM_STATE = 42

_BASE = {"n_estimators": 50, "max_depth": 16, "max_features": "sqrt", "random_state": RANDOM_STATE}
PRODUCTION_HYPERPARAMS: dict[str, dict] = {
    "speed": {**_BASE, "min_samples_leaf": 10},
    "volume": {**_BASE, "min_samples_leaf": 20},
}


def _round(metrics: dict[str, float]) -> dict[str, float]:
    return {k: round(float(v), 4 if k == "r2" else 3) for k, v in metrics.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="Report metrics without writing artifacts")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    split = time_aware_train_val_test_split(load_supervised_dataset(DATASET_PATH), 0.70, 0.15, 0.15)
    idx = np.linspace(0, len(split.X_train) - 1, TRAIN_SUBSAMPLE, dtype=int)
    X_train = split.X_train[idx]

    for target_type in ("speed", "volume"):
        for horizon in (15, 30, 60):
            name = f"{target_type}_model_h{horizon}"
            target = f"target_{target_type}_h{horizon}"
            ti = TARGET_NAMES.index(target)
            params = PRODUCTION_HYPERPARAMS[target_type]

            t0 = time.perf_counter()
            model = RandomForestRegressor(n_jobs=-1, **params).fit(X_train, split.y_train[idx, ti])
            train_sec = time.perf_counter() - t0
            val = calculate_regression_metrics(split.y_val[:, ti], model.predict(split.X_val)).to_dict()
            t1 = time.perf_counter()
            test_pred = model.predict(split.X_test)
            latency = (time.perf_counter() - t1) / len(split.X_test) * 1e6
            test = calculate_regression_metrics(split.y_test[:, ti], test_pred).to_dict()
            nodes = sum(e.tree_.node_count for e in model.estimators_)
            logger.info("%s: nodes=%s val_mae=%.3f test_mae=%.3f test_r2=%.4f",
                        name, f"{nodes:,}", val["mae"], test["mae"], test["r2"])
            if args.dry_run:
                continue

            model.n_jobs = 1  # inference runs inside a web worker
            joblib.dump(model, ARTIFACTS_DIR / f"{name}_v1.joblib", compress=3)
            card_path = ARTIFACTS_DIR / f"model_card_{name}_v1.json"
            card = json.loads(card_path.read_text(encoding="utf-8"))
            card.update(
                hyperparameters=params,
                train_samples=TRAIN_SUBSAMPLE,
                validation_metrics=_round(val),
                test_metrics=_round(test),
                training_time_sec=round(train_sec, 2),
                inference_latency_ms_per_1k=round(latency, 3),
                software_versions={
                    "sklearn": sklearn.__version__,
                    "numpy": np.__version__,
                    "python": platform.python_version(),
                },
                created_at=datetime.now(timezone.utc).isoformat(),
            )
            card_path.write_text(json.dumps(card, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
