# Pune Heterogeneous Traffic Vehicle-Flow Model Comparison Report

**Phase**: ML Phase 2F — Indian Traffic Domain Validation  
**Dataset**: Pune Heterogeneous Traffic Count Dataset (Jan 11–18, 2023, 8 morning sessions)  
**Locations**: 8 approaches across 3 major intersections (Alankar Chowk, Jehangir Chowk, RTO Chowk)  
**Chronological Split**: Train (Days 1–5, 4,160 samples), Validation (Days 6–7, 1,664 samples), Holdout Test (Day 8, 832 samples)  
**Evaluation Targets**: 15m & 30m future vehicle flow detection intensity and 15m modal class flow (Motorbike, Car, Bus, Truck)  

---

## 1. Executive Summary

Tree-based gradient boosting (**HistGradientBoostingRegressor**) and **RandomForestRegressor** substantially outperform baseline models across both 15-minute and 30-minute horizons. HistGradientBoosting achieves a test $R^2$ of **0.9586** with a true WAPE of **9.44%** at 15m, and test $R^2$ of **0.9555** with true WAPE of **12.05%** at 30m, compared to 0.6686 ($33.54\%$ WAPE) and 0.3228 ($63.78\%$ WAPE) for the persistence baseline.

---

## 2. Test Set Benchmark Results


> **Units:** the Pune targets are aggregated *detection intensity* values from the source dataset, not vehicle counts. MAE/RMSE here are on that scale and cannot be compared with the PeMS08 vehicle-count metrics (AUDIT-026). These Pune models are not packaged or served by the backend.

| Target | Horizon | Model | Test MAE | Test RMSE | Test $R^2$ | True Test WAPE | Train Time |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **`target_total_flow_h15`** | 15m | **HistGradientBoosting** | **464,801.08** | **1,571,730.56** | **0.9586** | **9.44%** | 0.28s |
| `target_total_flow_h15` | 15m | RandomForest | 639,952.91 | 2,344,067.19 | 0.9079 | 12.99% | 1.84s |
| `target_total_flow_h15` | 15m | Ridge | 1,716,010.04 | 3,632,924.76 | 0.7788 | 34.84% | 0.02s |
| `target_total_flow_h15` | 15m | Persistence | 1,651,549.59 | 4,447,139.60 | 0.6686 | 33.54% | 0.00s |
| `target_total_flow_h15` | 15m | SessionProfile | 2,059,746.94 | 3,427,433.53 | 0.8031 | 41.82% | 0.01s |
| | | | | | | | |
| **`target_total_flow_h30`** | 30m | **HistGradientBoosting** | **574,737.97** | **1,662,295.45** | **0.9555** | **12.05%** | 0.29s |
| `target_total_flow_h30` | 30m | RandomForest | 857,549.54 | 2,584,631.10 | 0.8924 | 17.98% | 1.85s |
| `target_total_flow_h30` | 30m | SessionProfile | 1,974,646.73 | 3,419,773.49 | 0.8116 | 41.40% | 0.01s |
| `target_total_flow_h30` | 30m | Ridge | 2,522,391.27 | 4,288,523.63 | 0.7038 | 52.89% | 0.02s |
| `target_total_flow_h30` | 30m | Persistence | 3,041,901.60 | 6,483,791.70 | 0.3228 | 63.78% | 0.00s |

---

## 3. Class-Specific 15-Minute Flow Forecasting Results

| Target Class | Model | Test MAE | Test RMSE | Test $R^2$ | True Test WAPE | Best Performer |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Motorbike** (`target_motorbike_flow_h15`) | **RandomForest** | **227,524.13** | **618,290.89** | **0.9254** | **15.20%** | **Random Forest** |
| | HistGradientBoosting | 235,961.50 | 923,596.73 | 0.8335 | 15.77% | |
| | Persistence | 473,166.78 | 1,155,716.28 | 0.7393 | 31.62% | |
| **Car** (`target_car_flow_h15`) | **HistGradientBoosting** | **420,978.66** | **1,874,115.56** | **0.8956** | **15.96%** | **HistGBDT** |
| | RandomForest | 460,326.31 | 2,244,601.64 | 0.8502 | 17.45% | |
| | Persistence | 936,674.08 | 3,259,087.60 | 0.6842 | 35.50% | |
| **Bus** (`target_bus_flow_h15`) | **HistGradientBoosting** | **22,345.12** | **56,464.65** | **0.9821** | **9.41%** | **HistGBDT** |
| | RandomForest | 45,871.86 | 106,197.45 | 0.9367 | 19.31% | |
| | Persistence | 72,690.89 | 223,655.03 | 0.7192 | 30.60% | |
| **Truck** (`target_truck_flow_h15`) | **HistGradientBoosting** | **51,959.60** | **177,044.51** | **0.9581** | **9.41%** | **HistGBDT** |
| | RandomForest | 95,363.37 | 236,787.16 | 0.9251 | 17.27% | |
| | Persistence | 169,023.53 | 451,365.99 | 0.7278 | 30.61% | |

---

## 4. Key Takeaways

1. **Horizon Degradation**: As expected, model error increases from 15m to 30m ($R^2$ decreases from 0.9586 to 0.9555 for HistGBDT; Persistence $R^2$ drops sharply from 0.6686 to 0.3228).
2. **Modal Dominance**: Motorbikes and passenger cars constitute $>88\%$ of detection intensity in Pune urban corridors. Heavy vehicles (buses and trucks) follow highly structured schedules, yielding high predictability ($R^2 > 0.95$).
3. **Causal Lag Efficacy**: 30-minute lookback windows within morning peak sessions provide strong predictive power without bridging overnight gaps.
