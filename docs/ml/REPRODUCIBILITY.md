# Traffic Vision AI — Machine Learning Reproducibility & Deployment Guide

## 1. Overview

This document provides a comprehensive end-to-end guide for reproducing the **Traffic Vision AI Machine Learning System**, including dataset acquisition, preprocessing, causal feature extraction, model training, benchmarking, production artifact packaging, and containerized deployment.

---

## 2. System Architecture

```text
Dataset Acquisition (PeMS08 & Pune India)
         ↓
Preprocessing & Canonical Validation (ml/preprocessing/)
         ↓
Strict Causal Feature Extraction (44 features: lags, rolling, momentum, calendar)
         ↓
Chronological Splitting (Train 70% | Val 15% | Test 15%)
         ↓
Model Training & Benchmarking (ml/training/)
   ├── Speed Forecasting (15m, 30m, 60m) → Random Forest Regressor
   ├── Volume Forecasting (15m, 30m, 60m) → Random Forest Regressor
   └── Congestion Classification (15m) → Balanced HistGradientBoostingClassifier
         ↓
Artifact Packaging & Model Cards (ml/artifacts/)
         ↓
FastAPI Preloaded Inference Engine (backend/app/ml/)
```

---

## 3. Production Model Artifacts

All 7 production model artifacts are packaged with companion JSON metadata cards:

| Artifact File | Companion Model Card | Target Variable | Horizon | Algorithm | Features | Test Metric |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: |
| `speed_model_h15_v1.joblib` | `model_card_speed_model_h15_v1.json` | `speed_kmh` | 15m | `RandomForestRegressor` | 44 | MAE: 1.92 km/h ($R^2$: 0.8663) |
| `speed_model_h30_v1.joblib` | `model_card_speed_model_h30_v1.json` | `speed_kmh` | 30m | `RandomForestRegressor` | 44 | MAE: 2.425 km/h ($R^2$: 0.7648) |
| `speed_model_h60_v1.joblib` | `model_card_speed_model_h60_v1.json` | `speed_kmh` | 60m | `RandomForestRegressor` | 44 | MAE: 2.911 km/h ($R^2$: 0.6497) |
| `volume_model_h15_v1.joblib` | `model_card_volume_model_h15_v1.json` | `vehicle_count` | 15m | `RandomForestRegressor` | 44 | MAE: 14.989 veh ($R^2$: 0.9729) |
| `volume_model_h30_v1.joblib` | `model_card_volume_model_h30_v1.json` | `vehicle_count` | 30m | `RandomForestRegressor` | 44 | MAE: 16.551 veh ($R^2$: 0.9662) |
| `volume_model_h60_v1.joblib` | `model_card_volume_model_h60_v1.json` | `vehicle_count` | 60m | `RandomForestRegressor` | 44 | MAE: 19.073 veh ($R^2$: 0.9555) |
| `congestion_model_h15_v1.joblib` | `model_card_congestion_model_h15_v1.json` | `congestion_level` | 15m | `HistGradientBoostingClassifier` | 44 | Macro F1: 67.05%, Detection Rate: 79.88% (card's validation and test metrics are identical — suspected copy; re-evaluate). **Optional; not used at runtime since AUDIT-007** |

> Test metrics above are copied from `ml/artifacts/model_card_*.json` (the source of truth; PeMS08 freeway test split, `train_samples: 300000` per card). The served corridor is urban Pune, so these metrics do not describe live accuracy. At runtime the congestion level is derived from the predicted speed / speed limit for every horizon, and `confidence_score` is tree agreement (see `docs/deployment.md` §20).

---

## 4. Quickstart — Running the Backend (No Raw Data Required)

The backend service only requires the pre-packaged `.joblib` model artifacts and does **not** require downloading the raw training datasets.

```bash
# 1. Clone the repository
git clone https://github.com/DSJamwal2004/Traffic_Vision_AI.git
cd Traffic_Vision_AI

# 2. Set up backend environment
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Configure environment variables
cp .env.example .env

# 4. Start backend server
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

---

## 5. Docker Deployment

The production Docker container packages the backend code, database migrations, and production ML model artifacts:

```bash
# Build Docker image from monorepo root
docker build -f backend/Dockerfile -t trafficvision-backend:latest .

# Run container
docker run -d \
  -p 8000:8000 \
  -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/trafficvision" \
  -e JWT_SECRET_KEY="your-secure-random-key-at-least-32-characters" \
  --name trafficvision-api \
  trafficvision-backend:latest
```

---

## 6. Full Training Pipeline Reproduction

To retrain the models from scratch using raw benchmark datasets:

```bash
# 1. Download PeMS08 benchmark dataset
python ml/scripts/download_pems08.py

# 2. Clean and preprocess into canonical format
python -m ml.preprocessing.runner

# 3. Extract 44 causal time-series features & future targets
python -m ml.features.runner

# 4. Train baseline and production candidate models
python -m ml.training.runner

# 5. Train dedicated congestion classifier and package artifacts
python -m ml.training.congestion_runner
```

---

## 7. Running Test Suites

```bash
# Execute ML pipeline test suite (96 tests)
pytest ml/tests -v

# Execute Backend & ML integration test suite (381 tests)
cd backend
pytest -v
```
