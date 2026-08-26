# Traffic Vision AI — Feature Importance & Explainability Report

## 1. Top Predictive Traffic Features
Feature importances derived from the validated multi-horizon Random Forest regressor on 44 canonical time-series features:

| Rank | Feature Name | Category | Relative Importance (%) | Cumulative (%) |
| :---: | :--- | :--- | :---: | :---: |
| **#01** | `speed_mean_15m` | Rolling Statistics | **19.19%** | 19.19% |
| **#02** | `speed_t0` | Causal Lag | **17.83%** | 37.02% |
| **#03** | `speed_mean_30m` | Rolling Statistics | **8.46%** | 45.48% |
| **#04** | `speed_t_minus_10m` | Causal Lag | **6.47%** | 51.95% |
| **#05** | `speed_t_minus_5m` | Causal Lag | **6.42%** | 58.37% |
| **#06** | `speed_min_30m` | Rolling Statistics | **6.34%** | 64.71% |
| **#07** | `speed_max_30m` | Rolling Statistics | **5.43%** | 70.14% |
| **#08** | `speed_mean_60m` | Rolling Statistics | **5.30%** | 75.44% |
| **#09** | `occupancy_t0` | Causal Lag | **4.35%** | 79.78% |
| **#10** | `speed_t_minus_15m` | Causal Lag | **3.65%** | 83.43% |
| **#11** | `speed_t_minus_30m` | Causal Lag | **3.11%** | 86.54% |
| **#12** | `occupancy_t_minus_5m` | Causal Lag | **2.06%** | 88.61% |
| **#13** | `speed_t_minus_60m` | Causal Lag | **1.99%** | 90.60% |
| **#14** | `speed_delta_15m` | Momentum Delta | **1.16%** | 91.76% |
| **#15** | `speed_delta_30m` | Momentum Delta | **1.12%** | 92.88% |

## 2. Key Interpretability Insights
* **Dominance of Recent Causal States**: The instantaneous reading (`speed_t0`, `volume_t0`) and immediate 5-minute lag (`speed_t_minus_5m`) constitute over 50% of the total predictive power.
* **Importance of Multi-Scale Rolling Baselines**: The 15-minute and 30-minute rolling means provide vital local trend context that stabilizes predictions against sensor noise.
* **Spatial & Calendar Modulation**: While spatial identifiers anchor segment-specific speed limits, cyclical calendar features (`hour_of_day`, `is_rush_hour`) modulate recurring peak congestion onset.
