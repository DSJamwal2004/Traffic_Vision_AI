# Traffic Vision AI — Error Analysis & Regime Evaluation

## 1. Horizon Degradation Analysis
Forecast accuracy degrades predictably as the prediction horizon extends into the future:

| Horizon | Best Model | Test MAE (km/h) | Test RMSE (km/h) | Test WAPE (%) | Test R² |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **15m** | RandomForest | 1.92 | 4.17 | 1.88% | 0.8663 |
| **30m** | RandomForest | 2.42 | 5.53 | 2.37% | 0.7648 |
| **60m** | RandomForest | 2.91 | 6.74 | 2.85% | 0.6497 |

## 2. Speed Error Breakdown by Traffic Regime (15m Horizon)

| Traffic Regime | Sample Count | Support (%) | Regime MAE (km/h) | Regime RMSE (km/h) | Regime WAPE (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Free Flow (>= 80 km/h)** | 435,821 | 95.8% | 1.56 | 3.01 | 1.49% |
| **Moderate Congestion (50-80 km/h)** | 13,578 | 3.0% | 9.34 | 13.07 | 14.06% |
| **Heavy Congestion (25-50 km/h)** | 4,928 | 1.1% | 11.40 | 16.62 | 28.24% |
| **Standstill (< 25 km/h)** | 593 | 0.1% | 19.35 | 22.73 | 122.75% |

## 3. Derived Congestion Classification Performance (15m Forecast)

* **Overall Classification Accuracy**: **97.90%**
* **Macro Precision**: **81.71%**
* **Macro Recall**: **59.67%**
* **Macro F1-Score**: **64.35%**

### Per-Class Metrics Table

| Congestion Class | Precision | Recall | F1-Score | Support (Samples) |
| :--- | :---: | :---: | :---: | :---: |
| **FREE_FLOW** | 99.06% | 99.43% | 99.24% | 435,821 |
| **MODERATE** | 67.68% | 68.24% | 67.96% | 13,578 |
| **HEAVY** | 73.49% | 54.67% | 62.69% | 4,928 |
| **STANDSTILL** | 86.61% | 16.36% | 27.52% | 593 |

### Confusion Matrix (Actual Rows vs. Predicted Columns)

| Actual \ Predicted | FREE_FLOW | MODERATE | HEAVY | STANDSTILL |
| :--- | :---: | :---: | :---: | :---: |
| **FREE_FLOW** | 433,328 | 2,404 | 87 | 2 |
| **MODERATE** | 3,879 | 9,265 | 430 | 4 |
| **HEAVY** | 240 | 1,985 | 2,694 | 9 |
| **STANDSTILL** | 6 | 35 | 455 | 97 |
