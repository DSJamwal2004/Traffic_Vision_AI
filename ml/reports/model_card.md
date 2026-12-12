# Traffic Vision AI — Model Card Documentation

## 1. Model Overview & Purpose
The **Traffic Vision AI Forecasting Suite** provides real-time, leakage-free multi-horizon speed, vehicle-volume, and congestion-level predictions for intelligent traffic monitoring, incident mitigation, and transit dispatch.

## 2. Intended Domain & Use Cases
* **Primary Application**: Multi-horizon arterial and freeway speed/flow forecasting (15, 30, and 60 minutes ahead).
* **Downstream Consumer**: On-demand forecasts in the Traffic Vision AI backend (Prediction Center, insights). Alerts are rule-based on live readings and are not driven by these models.
* **Target Hardware**: Microservices running containerized inference engines.

## 3. Packaged Model Artifacts Summary

| Artifact Name | Target | Horizon | Algorithm | Val MAE / F1 | Test MAE / F1 | Test R² | Latency |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| `speed_model_h15_v1.joblib` | `target_speed_h15` | 15m | RandomForestRegressor | MAE: 1.78 | MAE: 1.92 | 0.8663 | 0.98ms/1k |
| `speed_model_h30_v1.joblib` | `target_speed_h30` | 30m | RandomForestRegressor | MAE: 2.26 | MAE: 2.42 | 0.7648 | 0.83ms/1k |
| `speed_model_h60_v1.joblib` | `target_speed_h60` | 60m | RandomForestRegressor | MAE: 2.72 | MAE: 2.91 | 0.6497 | 0.80ms/1k |
| `volume_model_h15_v1.joblib` | `target_volume_h15` | 15m | RandomForestRegressor | MAE: 14.67 | MAE: 14.99 | 0.9729 | 1.03ms/1k |
| `volume_model_h30_v1.joblib` | `target_volume_h30` | 30m | RandomForestRegressor | MAE: 16.21 | MAE: 16.55 | 0.9662 | 0.97ms/1k |
| `volume_model_h60_v1.joblib` | `target_volume_h60` | 60m | RandomForestRegressor | MAE: 18.67 | MAE: 19.07 | 0.9555 | 0.90ms/1k |
| `congestion_model_h15_v1.joblib` | `target_congestion_h15` | 15m | HistGradientBoostingClassifier | F1: 67.05% | F1: 67.05% (identical to validation — suspected copy in the card; re-evaluate on the test split) | N/A | 2.95ms/1k |

## 4. Training & Data Lineage
* **Benchmark Dataset**: Caltrans Performance Measurement System (PeMS08, District 8 San Bernardino).
* **Training Window**: 2016-07-01 to 2016-08-13 (2,122,110 time-ordered samples available; each model was trained on a 300,000-sample subset, `train_samples` in the model cards).
* **Validation Window**: 2016-08-13 to 2016-08-22 (454,580 samples).
* **Holdout Test Window**: 2016-08-22 to 2016-08-31 (454,920 samples).
* **Feature Protocol**: 44 strictly causal time-series features (zero backward temporal leakage).

## 5. Ethical & Operational Limitations
* **Rare Event Degradation**: Extreme standstill events (< 25 km/h) are heavily minority (< 0.15% of observations); dedicated balanced classifiers are recommended over naive regression thresholds.
* **Geographic Specificity**: Caltrans PeMS08 models are optimized for multi-lane freeway topologies. For heterogeneous urban mixed-traffic environments (e.g. Pune dataset), distinct domain-adapted models are required.
* **Horizon Decay**: Predictability decays beyond 60 minutes as exogenous weather/accident events dominate over autoregressive traffic momentum.

## Serving notes (2026-11)
- The backend derives the congestion level from the predicted speed / segment speed limit at every horizon; this classifier is optional and not used at runtime (AUDIT-007).
- These models were trained on the PeMS08 freeway dataset; the served corridor is urban Pune, so these metrics do not describe live accuracy (AUDIT-006).
