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
* **ML**: Directory workspace established. Model research, dataset acquisition, and training pipelines are scheduled for the next development phase.
* **Frontend**: Placeholder established. UI/UX dashboard development is scheduled for a subsequent phase.

## Backend Documentation

Comprehensive backend documentation, API specs, and setup instructions are maintained in:
- [Backend Documentation Directory](backend/docs/)
- [API Reference](backend/docs/API_REFERENCE.md)
- [Architecture Design](backend/docs/ARCHITECTURE.md)
- [Setup & Running Locally](backend/docs/SETUP.md)
