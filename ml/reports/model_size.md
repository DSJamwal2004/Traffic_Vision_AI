# Production model size

The six speed/volume regressors were retrained (December 2026) so that one backend worker fits a 512 MB instance. Retrain with:

```bash
python -m ml.training.package_production            # from the repository root
```

## Change
| | Before | After |
|---|---|---|
| Hyperparameters | 50 trees, `max_depth=16`, `min_samples_leaf=1` | same, with `min_samples_leaf=10` (speed) / `20` (volume) |
| Tree nodes (6 models) | 9.04 M | 2.94 M |
| Artifacts on disk | 166 MB | 72 MB |
| Worker memory, models loaded | ~960 MB | ~350 MB (peak ~490 MB while loading) |

Training data, split, features and the 300 000-row training sample are unchanged. The memory figure also relies on `malloc_trim` after each artifact load (`backend/app/ml/model_registry.py`), which returns joblib's decompression buffers to the OS.

## Holdout accuracy (PeMS08 test period)
| Model | Test MAE before | after | Test R² before | after |
|---|---|---|---|---|
| speed h15 | 1.920 | 1.896 | 0.8663 | 0.8682 |
| speed h30 | 2.425 | 2.399 | 0.7648 | 0.7668 |
| speed h60 | 2.911 | 2.891 | 0.6497 | 0.6511 |
| volume h15 | 14.989 | 15.107 | 0.9729 | 0.9722 |
| volume h30 | 16.551 | 16.786 | 0.9662 | 0.9646 |
| volume h60 | 19.073 | 19.511 | 0.9555 | 0.9528 |

Speed (the input to congestion levels and alerts) improves slightly at every horizon; volume error rises 0.8–2.3%.

## Sweep (`min_samples_leaf`, `max_depth`)
| Config | speed h15 nodes | MAE | volume h60 nodes | MAE |
|---|---|---|---|---|
| depth 16, leaf 1 (old) | 1,000,858 | 1.920 | 2,094,650 | 19.073 |
| depth 16, leaf 10 | 434,434 | 1.896 | 834,916 | 19.099 |
| depth 16, leaf 25 | 288,036 | 1.901 | 467,418 | 19.728 |
| depth 12, leaf 1 | 218,150 | 1.954 | 325,004 | 20.864 |
| depth 12, leaf 10 | 133,802 | 1.940 | 243,878 | 20.741 |
