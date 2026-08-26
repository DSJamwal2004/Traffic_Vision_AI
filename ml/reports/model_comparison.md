# Traffic Vision AI — Model Comparison Benchmark Report

## 1. Experimental Overview
* **Dataset**: Caltrans PeMS08 Supervised Dataset
* **Split Protocol**: Chronological 70% Train / 15% Validation / 15% Test
* **Evaluation Strategy**: Model selection strictly based on **Validation Set**; **Test Set** reported for final generalization.

## 2. Speed Forecasting Comparison (km/h)

| Model | Horizon | Val MAE | Val RMSE | Val R² | Val WAPE | Test MAE | Test RMSE | Test R² | Test WAPE | Train Time (s) | Inf Latency (ms/1k) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **RandomForest** | 15m | 1.78 | 3.90 | 0.8662 | 1.73% | 1.92 | 4.17 | 0.8663 | 1.88% | 9.30s | 0.92ms |
| **HistGradientBoosting** | 15m | 1.80 | 3.85 | 0.8697 | 1.75% | 1.95 | 4.14 | 0.8682 | 1.90% | 4.40s | 2.23ms |
| **Persistence** | 15m | 1.93 | 4.17 | 0.8471 | 1.88% | 2.10 | 4.48 | 0.8459 | 2.06% | 0.00s | 0.01ms |
| **Ridge** | 15m | 1.93 | 4.00 | 0.8593 | 1.88% | 2.10 | 4.31 | 0.8572 | 2.05% | 0.32s | 0.26ms |
| **SeasonalProfile** | 15m | 3.54 | 8.22 | 0.4061 | 3.44% | 3.73 | 8.42 | 0.4559 | 3.64% | 0.41s | 0.48ms |
| **RandomForest** | 30m | 2.26 | 5.27 | 0.7563 | 2.20% | 2.42 | 5.53 | 0.7648 | 2.37% | 8.85s | 0.84ms |
| **HistGradientBoosting** | 30m | 2.29 | 5.21 | 0.7616 | 2.23% | 2.46 | 5.49 | 0.7684 | 2.41% | 2.60s | 2.31ms |
| **Persistence** | 30m | 2.51 | 5.79 | 0.7062 | 2.44% | 2.74 | 6.19 | 0.7055 | 2.68% | 0.00s | 0.01ms |
| **Ridge** | 30m | 2.54 | 5.44 | 0.7400 | 2.48% | 2.76 | 5.84 | 0.7378 | 2.70% | 0.27s | 0.25ms |
| **SeasonalProfile** | 30m | 3.56 | 8.20 | 0.4098 | 3.47% | 3.73 | 8.38 | 0.4607 | 3.65% | 0.37s | 0.45ms |
| **RandomForest** | 60m | 2.72 | 6.40 | 0.6417 | 2.65% | 2.91 | 6.74 | 0.6497 | 2.85% | 8.70s | 0.78ms |
| **HistGradientBoosting** | 60m | 2.79 | 6.31 | 0.6514 | 2.72% | 2.99 | 6.66 | 0.6586 | 2.92% | 2.56s | 2.15ms |
| **Persistence** | 60m | 3.27 | 7.66 | 0.4866 | 3.18% | 3.60 | 8.29 | 0.4704 | 3.51% | 0.00s | 0.01ms |
| **Ridge** | 60m | 3.34 | 6.94 | 0.5794 | 3.25% | 3.63 | 7.50 | 0.5668 | 3.54% | 0.24s | 0.25ms |
| **SeasonalProfile** | 60m | 3.51 | 8.21 | 0.4105 | 3.42% | 3.68 | 8.40 | 0.4556 | 3.60% | 0.30s | 0.46ms |

## 3. Volume Flow Forecasting Comparison (Vehicles / 5-min)

| Model | Horizon | Val MAE | Val RMSE | Val R² | Val WAPE | Test MAE | Test RMSE | Test R² | Test WAPE | Train Time (s) | Inf Latency (ms/1k) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **RandomForest** | 15m | 14.67 | 24.15 | 0.9728 | 6.33% | 14.99 | 24.31 | 0.9729 | 6.45% | 7.90s | 1.01ms |
| **HistGradientBoosting** | 15m | 15.11 | 24.00 | 0.9731 | 6.52% | 15.47 | 24.23 | 0.9731 | 6.66% | 2.70s | 2.27ms |
| **Ridge** | 15m | 17.12 | 26.58 | 0.9670 | 7.39% | 17.69 | 27.24 | 0.9660 | 7.61% | 0.23s | 0.25ms |
| **Persistence** | 15m | 19.21 | 29.68 | 0.9589 | 8.29% | 19.89 | 30.42 | 0.9576 | 8.56% | 0.00s | 0.01ms |
| **SeasonalProfile** | 15m | 27.78 | 48.12 | 0.8919 | 11.99% | 26.78 | 43.18 | 0.9145 | 11.53% | 0.28s | 0.43ms |
| **RandomForest** | 30m | 16.21 | 27.00 | 0.9660 | 6.99% | 16.55 | 27.15 | 0.9662 | 7.13% | 7.86s | 0.97ms |
| **HistGradientBoosting** | 30m | 16.86 | 26.91 | 0.9662 | 7.28% | 17.24 | 27.08 | 0.9664 | 7.43% | 2.69s | 2.23ms |
| **Ridge** | 30m | 20.56 | 31.79 | 0.9528 | 8.88% | 21.29 | 32.82 | 0.9506 | 9.17% | 0.22s | 0.24ms |
| **Persistence** | 30m | 23.79 | 36.42 | 0.9381 | 10.27% | 24.75 | 37.60 | 0.9352 | 10.66% | 0.00s | 0.01ms |
| **SeasonalProfile** | 30m | 27.54 | 47.91 | 0.8929 | 11.89% | 26.47 | 42.91 | 0.9155 | 11.41% | 0.29s | 0.44ms |
| **RandomForest** | 60m | 18.67 | 30.97 | 0.9553 | 8.05% | 19.07 | 31.11 | 0.9555 | 8.24% | 7.89s | 0.90ms |
| **HistGradientBoosting** | 60m | 19.82 | 31.23 | 0.9545 | 8.55% | 20.32 | 31.47 | 0.9545 | 8.77% | 2.68s | 2.24ms |
| **Ridge** | 60m | 27.61 | 41.23 | 0.9208 | 11.91% | 28.56 | 42.77 | 0.9160 | 12.33% | 0.22s | 0.23ms |
| **SeasonalProfile** | 60m | 28.18 | 48.43 | 0.8907 | 12.16% | 27.09 | 43.67 | 0.9124 | 11.70% | 0.29s | 0.44ms |
| **Persistence** | 60m | 33.79 | 49.77 | 0.8846 | 14.58% | 35.56 | 52.01 | 0.8757 | 15.36% | 0.00s | 0.01ms |
