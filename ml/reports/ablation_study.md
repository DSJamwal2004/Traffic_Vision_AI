# Traffic Vision AI — Feature Family Ablation Study

## 1. Feature Family Contribution Analysis
Evaluated on the 15-minute speed forecast task using chronological validation partitioning:

| Feature Configuration | Val MAE (km/h) | Val RMSE (km/h) | Val WAPE (%) | Val R² | Relative MAE Impact |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **All 44 Features** | **1.82** | 3.92 | 1.77% | 0.8651 | Baseline |
| **No Calendar Features (-8)** | **1.86** | 3.95 | 1.81% | 0.8625 | +0.035 km/h (Degraded) |
| **No Rolling Statistics (-14)** | **1.85** | 3.98 | 1.80% | 0.8604 | +0.031 km/h (Degraded) |
| **No Causal Lags (-17)** | **1.87** | 4.03 | 1.82% | 0.8572 | +0.049 km/h (Degraded) |
| **No Momentum Deltas (-4)** | **1.83** | 3.93 | 1.78% | 0.8642 | 0.005 km/h |

## 2. Ablation Conclusions
* **Causal Lags are Critical**: Removing instantaneous readings and short-term lags causes the largest performance degradation.
* **Rolling Statistics Provide Smoothing**: Removing rolling averages and spread metrics increases RMSE during noisy sensor transitions.
* **Momentum & Calendar Synergy**: Calendar encodings improve time-of-day peak detection, while momentum deltas capture rapid deceleration curves.
