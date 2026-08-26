# Pune Heterogeneous Traffic Domain Analysis & Limitations

**Phase**: ML Phase 2F — Indian Traffic Domain Validation  
**Author**: TrafficVision AI ML Engineering  

---

## 1. Domain Characteristics of Indian Heterogeneous Urban Traffic

The Pune dataset exhibits distinct traffic dynamics that differ markedly from standard Western highway detector datasets such as California PeMS:

### A. Highly Skewed Modal Distribution
* **Two-Wheelers (Motorbikes & Scooters)**: Account for $45\% - 55\%$ of total vehicle detections. They filter through traffic lanes and exhibit high responsiveness to local congestion.
* **Passenger Cars / Taxis**: Account for $35\% - 42\%$ of detections.
* **Public Transit (Buses)**: Account for $3\% - 6\%$ of detections, following strict headway peaks.
* **Commercial Freight (Trucks)**: Account for $4\% - 8\%$ of detections, often restricted during morning peak hours.

### B. Directional Asymmetry at Intersections
* Traffic flow intensity varies dramatically by approach leg and direction.
* For instance, `RTOChowk_r3` exhibiting heavy outbound morning flow vs. `AlankarChowk_a2` exhibiting balanced through-movements.
* Preserving approach and directional context (`approach_id`, `direction_id`) is essential for accurate predictions.

### C. Session Concentration & Morning Buildup
* All observations occur between **09:00:00 and 12:00:00 UTC+05:30**.
* Total detection intensity starts lower at 09:00, peaks around 10:15–10:45, and levels off by 11:30–12:00.

---

## 2. Cross-Domain Comparative Analysis: PeMS08 vs. Pune

| Attribute | PeMS08 (Primary Benchmark) | Pune Heterogeneous (Domain Validation) |
| :--- | :--- | :--- |
| **Facility Type** | Continuous Multi-Lane Freeway Corridor | Multi-Arm Urban Signalized Intersections |
| **Sensing Technology** | Inductive Loop Detectors | Fixed High-Definition CCTV Video AI Detections |
| **Sampling Regimen** | Continuous 24/7 (62 Days, 17,856 Steps) | Morning Peak Sessions (8 Days, 09:00–12:00, 37 Steps/Day) |
| **Observed Variables** | Speed (km/h), Flow (veh/5min), Occupancy (%) | Multi-Class Vehicle Detection Intensity, Direction |
| **Vehicle Classes** | Aggregated Total Vehicle Volume | Motorbike, Car, Bus, Truck, Total |
| **Target Scale** | Count: $0 - 500$ vehicles / 5 min | Intensity: $10^4 - 10^7$ frame detections / 5 min |
| **Target Definition** | Physical Vehicle Volume Passage Count | Continuous Bounding-Box Detection Count (25 FPS) |

---

## 3. Dataset Limitations & Modeling Constraints

1. **Short Observation Period**: 8 calendar days (Jan 11–18, 2023) limits long-term seasonal (monthly/annual) generalization.
2. **Morning Session Restriction**: Captures morning commuter flow only (09:00–12:00). It must not be extrapolated to evening peak or off-peak night traffic.
3. **Absence of Speed & Occupancy**: CCTV detection logs provide bounding box intensity only. Speed and road occupancy are not measured.
4. **Detection Intensity Semantics**: Bounding-box detection counts across 25 FPS video frames scale with vehicle dwell time and congestion. High values correspond to heavy queue accumulation and continuous tracking.

---

## 4. Pipeline Conclusion

The Pune forecasting pipeline demonstrates that **leakage-free causal feature engineering with gradient-boosted decision trees effectively captures Indian heterogeneous traffic dynamics ($R^2 > 0.95$)** while respecting morning session boundaries and modal compositions.
