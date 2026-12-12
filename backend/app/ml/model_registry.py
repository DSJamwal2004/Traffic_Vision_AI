"""
app/ml/model_registry.py

Preloads, validates, and manages pre-trained ML forecasting models and classifiers.
Provides in-memory cached singletons for sub-millisecond inference latency.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

# Ensure monorepo root is on sys.path so any unpickling dependencies resolve cleanly
monorepo_root = Path(__file__).resolve().parents[3]
if monorepo_root.exists() and str(monorepo_root) not in sys.path:
    sys.path.insert(0, str(monorepo_root))

import joblib

logger = logging.getLogger(__name__)

SUPPORTED_HORIZONS: tuple[int, ...] = (15, 30, 60)
_RETRY_AFTER_SECONDS = 60.0


def _release_freed_heap() -> None:
    """
    Return freed heap pages to the operating system (glibc only).

    Decompressing a joblib artifact allocates large temporary buffers. glibc
    keeps the freed pages, so after loading all models a worker would hold
    ~450 MB it no longer uses. Trimming after each load keeps both the peak
    and the steady-state memory close to the size of the trees themselves,
    which is what lets one worker run on a 512 MB instance. No-op elsewhere.
    """
    if not sys.platform.startswith("linux"):
        return
    try:
        import ctypes

        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


class ModelArtifactNotFoundError(FileNotFoundError):
    """Raised when a required model artifact or model card is missing from disk."""


class ModelArtifactValidationError(ValueError):
    """Raised when a loaded model artifact fails schema or compatibility checks."""


class ModelRegistry:
    """
    Singleton registry managing pre-trained model artifacts for TrafficVision AI.

    Life-cycle:
      - Initialized and validated at application startup.
      - Cached in memory.
      - Never re-trains during API requests.
    """

    _instance: ModelRegistry | None = None
    _last_error: str | None = None
    _last_failure_at: float = 0.0

    def __init__(self, artifacts_dir: Path | str | None = None) -> None:
        self.artifacts_dir = self._resolve_artifacts_dir(artifacts_dir)
        self.speed_models: dict[int, Any] = {}
        self.volume_models: dict[int, Any] = {}
        self.congestion_model_h15: Any | None = None
        self.model_cards: dict[str, dict[str, Any]] = {}
        self._is_loaded: bool = False

    @classmethod
    def get_instance(cls, artifacts_dir: Path | str | None = None) -> ModelRegistry:
        """Get or create singleton ModelRegistry instance."""
        if cls._instance is None and cls._last_error and time.monotonic() - cls._last_failure_at < _RETRY_AFTER_SECONDS:
            # Do not re-read ~150 MB of artifacts on every request after a failure.
            raise ModelArtifactValidationError(f"Models unavailable (retrying later): {cls._last_error}")
        if cls._instance is None:
            # Publish the singleton only after every required model loaded
            # (AUDIT-030): a failed load must not leave a half-initialised
            # registry behind for later callers.
            registry = ModelRegistry(artifacts_dir=artifacts_dir)
            try:
                registry.load_all_models()
            except Exception as exc:
                cls._last_error = f"{type(exc).__name__}: {exc}"
                cls._last_failure_at = time.monotonic()
                raise
            cls._last_error = None
            cls._instance = registry
        return cls._instance

    @classmethod
    def status(cls) -> dict[str, Any]:
        """Model status for readiness checks (no secrets, no file paths)."""
        registry = cls._instance
        if registry is None or not registry.is_loaded:
            return {"loaded": False, "error": cls._last_error}
        return {
            "loaded": True,
            "horizons": sorted(registry.speed_models),
            "artifacts": sorted(registry.model_cards),
            # AUDIT-006: make the training domain visible (PeMS08 is a US freeway
            # dataset; the served corridor is urban Pune).
            "training_datasets": sorted(
                {str(card.get("dataset_name")) for card in registry.model_cards.values() if card.get("dataset_name")}
            ),
            "congestion_source": "speed/limit ratio (AUDIT-007)",
        }

    @staticmethod
    def _resolve_artifacts_dir(custom_path: Path | str | None) -> Path:
        """Resolve the path containing serialized model artifacts."""
        if custom_path:
            p = Path(custom_path)
            if p.exists():
                return p

        # Check environment variable
        env_path = os.getenv("ML_ARTIFACTS_DIR")
        if env_path:
            p = Path(env_path)
            if p.exists():
                return p

        # Check common project directory paths
        candidates = [
            Path(__file__).resolve().parents[3] / "ml" / "artifacts",  # Monorepo root
            Path(__file__).resolve().parents[2] / "ml" / "artifacts",  # Monorepo alternative
            Path(__file__).resolve().parents[1] / "ml" / "artifacts",
            Path("/app/ml/artifacts"),                                  # Docker container
            Path("ml/artifacts"),                                       # Current working dir
            Path("../ml/artifacts"),
        ]

        for cand in candidates:
            if cand.exists() and (cand / "speed_model_h15_v1.joblib").exists():
                return cand

        # Fallback to candidate that exists even if empty (for tests/mocking)
        for cand in candidates:
            if cand.exists():
                return cand

        return candidates[0]

    def load_all_models(self) -> None:
        """
        Load and validate all 7 pre-trained models and their companion metadata cards.
        """
        logger.info("Initializing ModelRegistry from artifacts directory: %s", self.artifacts_dir)

        # 1. Load Speed & Volume Models for 15m, 30m, 60m
        for h in SUPPORTED_HORIZONS:
            # Speed Model
            speed_name = f"speed_model_h{h}_v1"
            self.speed_models[h] = self._load_and_validate_artifact(speed_name, expected_type="regressor")

            # Volume Model
            vol_name = f"volume_model_h{h}_v1"
            self.volume_models[h] = self._load_and_validate_artifact(vol_name, expected_type="regressor")

        # 2. Dedicated 15-minute congestion classifier: optional. Since AUDIT-007
        #    congestion is derived from the speed/limit ratio at every horizon, so
        #    a failure here is logged but does not make the registry unusable.
        cong_name = "congestion_model_h15_v1"
        try:
            self.congestion_model_h15 = self._load_and_validate_artifact(cong_name, expected_type="classifier")
        except (ModelArtifactNotFoundError, ModelArtifactValidationError) as exc:
            self.congestion_model_h15 = None
            logger.warning("Optional congestion classifier not loaded: %s", exc)

        self._is_loaded = True
        logger.info(
            "ModelRegistry loaded %d speed/volume models (optional classifier: %s).",
            len(self.speed_models) + len(self.volume_models),
            "loaded" if self.congestion_model_h15 is not None else "not loaded",
        )

    def _load_and_validate_artifact(self, base_name: str, expected_type: str) -> Any:
        """
        Load single joblib model and companion JSON card, performing contract validation.
        """
        model_path = self.artifacts_dir / f"{base_name}.joblib"
        card_path = self.artifacts_dir / f"model_card_{base_name}.json"

        if not model_path.exists():
            raise ModelArtifactNotFoundError(
                f"Required model artifact missing: {model_path}. "
                f"Ensure offline ML training has generated all production artifacts."
            )

        if not card_path.exists():
            raise ModelArtifactNotFoundError(
                f"Companion model card metadata missing: {card_path}."
            )

        # Load metadata card
        try:
            with open(card_path, "r", encoding="utf-8") as f:
                card_data = json.load(f)
        except Exception as e:
            raise ModelArtifactValidationError(f"Failed to parse model card {card_path}: {e}") from e

        # Load joblib model
        try:
            model = joblib.load(model_path)
            _release_freed_heap()
        except Exception as e:
            raise ModelArtifactValidationError(f"Failed to load joblib artifact {model_path}: {e}") from e

        # Contract Validation: Validate feature expectations
        if hasattr(model, "n_features_in_") and model.n_features_in_ != 44:
            raise ModelArtifactValidationError(
                f"Model {base_name} expects {model.n_features_in_} features, but schema requires 44."
            )

        # Record the card only for models that actually loaded (readiness lists them).
        self.model_cards[base_name] = card_data
        logger.debug("Loaded and verified model: %s (algorithm: %s)", base_name, card_data.get("algorithm"))
        return model

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded
