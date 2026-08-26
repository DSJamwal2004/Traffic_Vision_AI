# Traffic Vision AI

Smart Traffic Prediction & Congestion Management System — Personal Monorepo.

## Project Overview

Traffic Vision AI is an intelligent traffic management platform designed to ingest traffic sensor and camera feeds, detect congestion patterns, forecast traffic flow using machine learning, and provide operational routing and incident insights.

## Monorepo Architecture

```text
Traffic_Vision_AI/
│
├── backend/               # FastAPI async backend service (Milestones 1–4 complete)
│   ├── app/               # Application source (routers, services, repositories, models)
│   ├── alembic/           # PostgreSQL async database migrations (0001–0009)
│   ├── tests/             # Pytest test suite (372 items)
│   ├── docs/              # Detailed backend architectural & API documentation
│   ├── Dockerfile         # Production container definition
│   └── entrypoint.sh      # Container bootstrap and automated migration runner
│
├── ml/                    # Machine Learning workspace (Upcoming Phase)
│   ├── data/              # Raw and processed traffic datasets
│   ├── preprocessing/     # Data cleaning and feature transformation pipelines
│   ├── features/          # Feature store & feature extraction logic
│   ├── training/          # Model training scripts and pipelines
│   ├── evaluation/        # Validation, benchmarking, and metrics
│   ├── artifacts/         # Serialized model weights and metadata
│   ├── reports/           # Training and evaluation performance reports
│   ├── scripts/           # ML utility automation
│   └── tests/             # ML unit and regression tests
│
├── frontend/              # Web Dashboard & Visual Interface (Future Phase)
│
├── docs/                  # System-wide documentation
│   ├── architecture/      # High-level system design and architecture specs
│   ├── ml/                # ML model design, data schema, and experiment tracking
│   ├── deployment/        # Containerization, CI/CD, and cloud infrastructure guides
│   └── reference/         # Project reference specifications and requirements
│
└── .github/               # CI/CD workflows
    └── workflows/
        └── backend-ci.yml # Automated backend testing, migrations & Docker validation
```

## Current Status

* **Backend**: Completed through **Milestone 4** (Production-ready FastAPI service, complete RBAC authentication, camera management, segment tracking, routing & maps integration, predictive analytics, alert evaluation, notification pipeline, and database optimization).
* **Machine Learning**: Completed through **ML Phase 2** (PeMS08 ingestion, Pune India domain validation, 44-feature causal engineering, multi-horizon Speed/Volume Random Forest models, 15m Balanced HistGBDT congestion classifier, preloaded sub-millisecond FastAPI inference engine, and end-to-end release gate).
* **Frontend**: Placeholder established. UI/UX dashboard development is scheduled for a subsequent phase.

## Documentation

- **[ML Architecture & Reproducibility Guide](docs/ml/REPRODUCIBILITY.md)**
- **[Model Cards & Metadata](ml/reports/model_card.md)**
- **[PeMS08 Baseline Comparison Report](ml/reports/model_comparison.md)**
- **[Pune Indian Traffic Domain Analysis](ml/reports/pune_domain_analysis.md)**
- **[Backend Architecture Design](backend/docs/ARCHITECTURE.md)**
- **[Backend API Reference](backend/docs/API_REFERENCE.md)**
- **[Backend Setup & Running Locally](backend/docs/SETUP.md)**
