# Traffic Vision AI

> **Smart traffic monitoring, forecasting and congestion management for an urban corridor in Pune, India**

![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react)
![TypeScript](https://img.shields.io/badge/TypeScript-6-3178C6?style=flat-square&logo=typescript)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?style=flat-square&logo=vite)
![Tailwind](https://img.shields.io/badge/Tailwind-4-06B6D4?style=flat-square&logo=tailwindcss)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%2B-336791?style=flat-square&logo=postgresql)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.5.2-F7931E?style=flat-square&logo=scikitlearn)
![TomTom](https://img.shields.io/badge/Live_data-TomTom_Traffic_API-DF1B12?style=flat-square)

Traffic Vision AI is a full-stack control-room platform. It ingests live traffic for 20 road segments around Hinjewadi, Wakad, Baner and Aundh, then:

- shows the corridor on a live congestion map,
- forecasts speed, volume and congestion 15, 30 and 60 minutes ahead with machine-learning models,
- raises and auto-resolves congestion alerts and notifies operators,
- compares routes by estimated travel time,
- summarises it all in analytics, AI insights and reports.

## 🌐 Live deployment

| | |
|---|---|
| **App** | https://traffic-vision-ai-green.vercel.app |
| **API health** | https://trafficvision-api-pm83.onrender.com/api/v1/health |

The backend runs on Render's free plan, which sleeps after 15 minutes without traffic. **The first request after a pause can take ~50 seconds** while it wakes up. Register an account to look around (new accounts are `PUBLIC_USER`); operator features need a role granted by an administrator.

---

## 📑 Contents

- [Features](#-features)
- [How it works](#-how-it-works)
- [Data: live, synthetic and generated](#-data-live-synthetic-and-generated)
- [Machine learning](#-machine-learning)
- [Tech stack](#-tech-stack)
- [Repository structure](#-repository-structure)
- [Running locally](#-running-locally)
- [Testing and CI](#-testing-and-ci)
- [Deployment](#-deployment)
- [Configuration reference](#-configuration-reference)
- [Security](#-security)
- [Limitations](#-limitations)
- [Documentation index](#-documentation-index)

---

## ✨ Features

### Control-room dashboard
- Dot-matrix **status board** (styled after highway variable-message signs): segments live, segments moving well (free flow or light), active and critical alerts, plus a strip showing the state of every segment.
- **Live MapLibre map** of the corridor. Each segment is coloured by congestion (free flow, light, moderate, heavy, standstill), cameras are marked, and clicking a segment selects it.
- **Busiest segment** panel with current speed and vehicle count, its +15/+30/+60 min forecast, active alerts and the latest AI insight.
- A **feed-freshness indicator** whose "delayed" threshold follows the ingestion interval.

### Traffic Explorer (`/traffic`)
- Every segment with its endpoints (e.g. "Wakad Bridge to Balewadi"), length, posted limit and **measured free-flow speed**.
- Segment detail:
  - "Right now": speed as a share of its usual speed.
  - 24-hour speed and volume chart.
  - Hourly trends compared with last week (operators only).
  - Alerts on the segment, AI insight and linked camera.

### Prediction Center (`/predictions`)
- On-demand forecasts at 15, 30 or 60 minutes for any segment: speed, congestion level, estimated vehicles and **model agreement** (how closely the forest's trees agree).
- Observed-vs-forecast speed chart and forecast history.
- Forecasts are refused, with a reason, when the last hour of readings is incomplete. They are never silently wrong.

### Route Intelligence (`/routes`)
- Six seeded routes, e.g. Hinjewadi to University via Baner Road or via Aundh.
- Side-by-side comparison of estimated travel times from live segment speeds, with an optional OSRM free-flow fallback.

### Alerts and incidents (`/alerts`)
- One rule set for all readings:
  - HEAVY raises a HIGH alert.
  - STANDSTILL raises a CRITICAL alert, escalating an existing alert where there is one.
  - Recovery auto-resolves system alerts.
- Acknowledge, resolve and incident workflow. Every active ADMIN and TRAFFIC_CONTROLLER is notified once per event.

### Notifications (`/notifications`)
- Inbox with unread counts and a bell in the header.

### Analytics and reports (`/analytics`, `/reports`)
- Network summary, peak hours and per-segment hourly profiles. Hours are grouped in UTC whatever the database time zone.
- **AI insights**: rule-based risk assessments built from current state, weekly trends and forecasts. Each one lists the evidence behind it.
- Printable prediction reports, with a print stylesheet.

### Administration (`/admin`)
- Create, edit and deactivate cameras, segments and routes.
  - Moving a segment clears its calibrated probe point and free-flow speed.
  - Route distances are re-totalled automatically.
- User management through the API: role changes and account deactivation. A deactivated user is signed out immediately.

### Accounts and roles
- JWT authentication with three roles: `ADMIN`, `TRAFFIC_CONTROLLER` and `PUBLIC_USER`.
- Self-registration only ever creates `PUBLIC_USER`. The first ADMIN is bootstrapped from the command line.
- Changing a password or deactivating an account revokes existing tokens (token versioning).

### Design
- Dark "traffic control room" visual language:
  - Fonts: Barlow, Barlow Condensed and Doto (dot-matrix), all self-hosted.
  - Signal colours based on road-sign conventions.
- GSAP motion that respects `prefers-reduced-motion`.
- Responsive from phone to desktop, keyboard accessible, with screen-reader labels.

---

## 🏗 How it works

```mermaid
flowchart LR
    subgraph Sources
        TT[TomTom Traffic API<br/>live flow]
        SIM[Simulation provider<br/>demo mode]
    end

    subgraph Backend [FastAPI backend]
        ING[Lease-guarded<br/>ingestion runner] --> DB[(PostgreSQL)]
        ING --> AL[Alert engine]
        AL --> NOTIF[Notifications]
        API[REST API /api/v1] --> DB
        API --> ML[Prediction engine<br/>RandomForest models]
        API --> INS[Insights & analytics]
    end

    subgraph Frontend [React SPA]
        TQ[TanStack Query polling] --> UI[Dashboard · Map · Explorer<br/>Predictions · Routes · Alerts]
    end

    TT --> ING
    SIM --> ING
    TQ <-->|HTTPS + JWT| API
```

- **Ingestion.** A background runner polls the traffic provider every `TRAFFIC_SIMULATION_INTERVAL_SECONDS` (300 s with TomTom). It writes one reading per segment and evaluates alerts. Several web workers or replicas compete for a **database lease**, so exactly one of them ingests. The owner renews the lease every 15 s. If the owner dies, a standby takes over within about a minute.
- **TomTom provider.**
  - Calls Flow Segment Data v4 at each segment's **calibrated probe point**.
  - Stores TomTom's measured free-flow speed on the segment.
  - Judges congestion against that free-flow speed rather than the posted limit.
  - Skips low-confidence answers. It never invents data.
  - Retries 429 and 5xx responses with backoff.
  - TomTom provides no vehicle counts or occupancy, so the provider estimates them from the speed drop.
- **Probe calibration.** `scripts/calibrate_probe_points.py` routes each segment with TomTom Routing v1. It then pins the query point to the routed road, preferring the more important road class. Without this, a probe can land on a side street.
- **Forecasting.** Readings are resampled into twelve 5-minute buckets, and 44 causal features are built. The PeMS08-trained forests then predict speed and volume. Speeds are rescaled by the segment's reference speed, because the models were trained on a freeway with ~105 km/h limits.

---

## 📊 Data: live, synthetic and generated

| Layer | Source |
|---|---|
| **Geography** | Real Pune coordinates: 20 segments, 10 cameras, 6 routes (`backend/scripts/seed_demo.py`) |
| **Live traffic** | **TomTom Traffic API** (production), or the built-in random-walk simulator (`TRAFFIC_PROVIDER=simulation`) |
| **History** | 7 days of synthetic readings (~40,000) with weekday/weekend and rush-hour profiles per road type, so charts and forecasts work from the first minute |
| **Free-flow speeds and probe points** | Measured by TomTom and pinned by the calibration script |
| **Predictions, alerts, insights** | Generated by the backend from the data above |

More detail: [docs/demo-data.md](docs/demo-data.md), [docs/real-time-data.md](docs/real-time-data.md), [backend/docs/realtime-traffic.md](backend/docs/realtime-traffic.md).

---

## 🧠 Machine learning

- **Dataset:** PeMS08 (Caltrans District 8 freeway sensors). The split is chronological: 70% train, 15% validation, 15% test. The models train on a 300,000-row time-uniform sample.
- **Features:** 44 strictly causal features:
  - lags and rolling statistics of speed, volume and occupancy over 5–60 minutes,
  - deltas,
  - cyclical hour and day-of-week encodings,
  - rush-hour and weekend flags.
- **Models:** six RandomForest regressors (speed and volume, each at 15, 30 and 60 min). There is also an optional HistGradientBoosting congestion classifier.
- **Sizing:** the forests use `min_samples_leaf` (10 for speed, 20 for volume), so one backend worker (~350 MB) fits a 512 MB instance. See [ml/reports/model_size.md](ml/reports/model_size.md).

| Holdout (PeMS08 test) | Speed MAE (km/h) | Speed R² | Volume MAE (veh/5 min) | Volume R² |
|---|---|---|---|---|
| +15 min | 1.90 | 0.868 | 15.1 | 0.972 |
| +30 min | 2.40 | 0.767 | 16.8 | 0.965 |
| +60 min | 2.89 | 0.651 | 19.5 | 0.953 |

The models were trained on freeway data, so the UI labels urban forecasts as **indicative**.

Rebuild the production artifacts with `python -m ml.training.package_production` from the repository root. The full pipeline (download, preprocess, features, benchmark) is in [docs/ml/REPRODUCIBILITY.md](docs/ml/REPRODUCIBILITY.md). Experiment write-ups live in [ml/reports/](ml/reports): model comparison, ablation study, feature importance, error analysis, Pune domain analysis and the model card.

---

## 🧰 Tech stack

| Area | Technology |
|---|---|
| Frontend | React 19, TypeScript 6, Vite 8, Tailwind CSS 4, TanStack Query 5, React Router, MapLibre GL 6 (CARTO dark basemap), Recharts 3, GSAP 3, lucide-react |
| Backend | FastAPI 0.115, SQLAlchemy 2 (async, asyncpg), Alembic, Pydantic 2, httpx, PyJWT, passlib/bcrypt |
| ML | scikit-learn 1.5.2, NumPy, joblib |
| Database | PostgreSQL 16+ (18 in local development, Neon in production) |
| Testing | pytest (SQLite and PostgreSQL), Vitest + Testing Library, Playwright |
| Delivery | Docker, GitHub Actions, Render (backend), Vercel (frontend), Neon (database) |

---

## 📂 Repository structure

```
Traffic_Vision_AI/
├── backend/                 FastAPI service
│   ├── app/
│   │   ├── routers/         REST endpoints (auth, segments, readings, predictions, routes, alerts, analytics, …)
│   │   ├── services/        Business logic, TomTom provider, ingestion runner, alert engine, insights
│   │   ├── repositories/    Database access
│   │   ├── models/ schemas/ SQLAlchemy models and Pydantic schemas
│   │   ├── ml/              Model registry and prediction engine
│   │   └── workers/         Dedicated ingestion worker
│   ├── alembic/             Migrations 0001–0018
│   ├── scripts/             create_admin, seed_demo, calibrate_probe_points, prune_readings, …
│   ├── tests/               pytest suite
│   └── Dockerfile           Production image (build context: repository root)
├── frontend/                React SPA
│   ├── src/pages/           Dashboard, TrafficExplorer, PredictionCenter, RouteIntelligence, Alerts, Analytics, Reports, Admin, …
│   ├── src/components/      UI primitives, map, layout
│   ├── e2e/                 Playwright smoke test
│   └── vercel.json          SPA rewrites and security headers
├── ml/                      Training pipeline, evaluation, reports and production artifacts (ml/artifacts)
├── docs/                    Deployment, real-time data, demo data and ML reproducibility guides
├── render.yaml              Render Blueprint for the backend
└── .github/workflows/       Backend and frontend CI
```

---

## 🚀 Running locally

### Prerequisites
- Python 3.12
- Node.js 20+
- PostgreSQL 16+

### 1. Database
```sql
CREATE DATABASE trafficvision;
```

### 2. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                 # edit DATABASE_URL if your credentials differ
python -m alembic upgrade head
python scripts/create_admin.py --email you@example.com --full-name "Your Name"   # password is prompted
python scripts/seed_demo.py          # demo corridor + 7 days of history
uvicorn app.main:app --reload --port 8000
```

Choose a live data source in `backend/.env`:
```env
# Demo: simulated traffic every 15 s
TRAFFIC_INGESTION_ENABLED=true
TRAFFIC_PROVIDER=simulation
TRAFFIC_SIMULATION_INTERVAL_SECONDS=15

# Real: TomTom (free key at developer.tomtom.com; ~2,300 requests/day for 20 segments at 300 s)
TRAFFIC_INGESTION_ENABLED=true
TRAFFIC_PROVIDER=tomtom
TOMTOM_API_KEY=<your key>
TRAFFIC_SIMULATION_INTERVAL_SECONDS=300
```

With TomTom, pin the probe points once. The script previews by default; `--apply` writes the changes:
```bash
python scripts/calibrate_probe_points.py           # preview
python scripts/calibrate_probe_points.py --apply
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev        # http://localhost:3000, proxies /api to http://localhost:8000
```

### Docker (backend)
```bash
docker build -f backend/Dockerfile -t trafficvision-backend .
docker run -p 8000:8000 --env-file backend/.env \n  -e DATABASE_URL=postgresql+asyncpg://postgres:<password>@host.docker.internal:5432/trafficvision \n  trafficvision-backend
```
The entrypoint applies migrations before Uvicorn starts. Inside the container, `localhost` is the container itself, so point `DATABASE_URL` at `host.docker.internal` to reach a database on your machine.

---

## 🧪 Testing and CI

| Suite | Command | Size |
|---|---|---|
| Backend (SQLite, fast default) | `cd backend && pytest` | 715 tests (5 PostgreSQL-only skipped) |
| Backend (PostgreSQL) | `TEST_DATABASE_URL=postgresql+asyncpg://…/trafficvision_test pytest` | 715 tests |
| ML | `pytest ml/tests` (from the repository root) | 96 tests |
| Frontend unit | `cd frontend && npm test -- --run` | 131 tests |
| Frontend checks | `npx tsc -b && npm run lint && npm run build` | |
| End-to-end | `npx playwright test` with `E2E_EMAIL` / `E2E_PASSWORD` set | login → dashboard smoke |

GitHub Actions runs on every push and pull request:
- **Backend CI:** syntax and import check, API-reference drift check, migrations up/down/up on PostgreSQL, the test suite on PostgreSQL and SQLite, and a Docker build.
- **Frontend CI:** type check, lint, unit tests and production build.

---

## 🚢 Deployment

The live deployment runs entirely on free tiers:

```mermaid
flowchart LR
    U[Browser] --> V[Vercel<br/>static SPA]
    U -->|HTTPS + JWT| R[Render<br/>Docker web service<br/>1 worker, 512 MB]
    R --> N[(Neon PostgreSQL<br/>Singapore)]
    R -->|every 300 s| T[TomTom Traffic API]
```

1. **Neon:** create a project and copy the **direct** connection string (not the `-pooler` one). Paste it unchanged; the backend rewrites `postgres://` and `sslmode` for asyncpg.
2. **Render:** create a **New → Blueprint** from this repository. [`render.yaml`](render.yaml) creates the Docker web service, generates `JWT_SECRET_KEY` and asks for `DATABASE_URL`, `ALLOWED_ORIGINS` and `TOMTOM_API_KEY`.
3. **Vercel:** import the repository with root directory `frontend` and set `VITE_API_BASE_URL` to the Render URL **before** the first build.
4. Put the Vercel origin into `ALLOWED_ORIGINS` on Render.
5. From your machine, with `DATABASE_URL` pointing at Neon, run `create_admin.py`, `seed_demo.py` and `calibrate_probe_points.py --apply`. Render's free plan has no shell.

Every push to `main` redeploys both services. The full guide, with production guards, health checks, rate limiting, CSP and retention, is in [docs/deployment.md](docs/deployment.md).

---

## ⚙️ Configuration reference

The most important backend variables (all are listed in [`backend/.env.example`](backend/.env.example) and [docs/deployment.md](docs/deployment.md#6-environment-variables)):

| Variable | Purpose |
|---|---|
| `APP_ENV` | `production` enables the startup guards and disables `/docs` |
| `DATABASE_URL` | PostgreSQL URL (`postgres://`, `postgresql://` or `postgresql+asyncpg://`) |
| `JWT_SECRET_KEY` | ≥ 32 random characters; placeholder or low-entropy values are rejected in production |
| `ALLOWED_ORIGINS` | Exact frontend origin(s); `*` is rejected in production |
| `TRAFFIC_INGESTION_ENABLED` / `TRAFFIC_PROVIDER` | Turn the feed on; `tomtom` or `simulation` |
| `TOMTOM_API_KEY` | TomTom key (secret) |
| `TRAFFIC_SIMULATION_INTERVAL_SECONDS` | Poll interval (≥ 60 for TomTom) |
| `WEB_CONCURRENCY` | Uvicorn workers; each loads the models (~350 MB) |
| `RATE_LIMIT_TRUSTED_PROXY_HOPS` | `1` behind a load balancer such as Render's |
| `MAPS_ROUTING_ENABLED` | Opt-in OSRM free-flow travel times for routes |

Frontend: `VITE_API_BASE_URL` (backend origin; a build-time value, and public).

---

## 🔒 Security

- **Startup guards.** Production refuses to start with a weak or placeholder JWT secret or a wildcard CORS origin.
- **Passwords and tokens.** Passwords are hashed with bcrypt. Tokens carry a version that is bumped on password changes and deactivation.
- **Rate limiting.** Login, registration and password changes are rate limited with counters in the database, so limits hold across workers. IPv6 clients are grouped by /64.
- **Logging.**
  - SQL parameters are never logged (`hide_parameters`).
  - httpx request logging is muted, because TomTom URLs carry the key.
  - Secrets are held as `SecretStr`.
- **Frontend headers.** Strict Content-Security-Policy (no inline scripts), `X-Frame-Options: DENY`, `nosniff`, strict referrer and permissions policies (`frontend/vercel.json`).
- **Docker.** The image runs as a non-root user.

---

## 🚧 Limitations

- **Forecast domain shift.** The models learned freeway dynamics (PeMS08), so urban forecasts are indicative. The demo history is synthetic until the live feed has filled the forecast window.
- **Estimated counts.** TomTom gives speeds only; vehicle counts and occupancy are estimated from the speed drop.
- **Free-tier hosting.** The backend sleeps after 15 idle minutes, and live ingestion pauses while it sleeps.
- **Polling.** The UI polls over REST (TanStack Query). There is no WebSocket or SSE streaming yet.
- **No camera ingestion.** Cameras are metadata only; there is no video analytics.
- **No navigation.** The map shows segment states, not turn-by-turn directions.

## 🔮 Future work

- Retrain or fine-tune the forecast models on accumulated live Pune data.
- Server-sent events for push updates.
- Camera or loop-detector counts in place of estimated volumes.
- Wider coverage beyond the western Pune corridor.

---

## 📚 Documentation index

| Document | What it covers |
|---|---|
| [docs/deployment.md](docs/deployment.md) | Neon + Render + Vercel walkthrough, environment variables, guards, health checks, rate limits, CSP |
| [docs/real-time-data.md](docs/real-time-data.md) | Switching from simulation to TomTom, calibration, known limitations |
| [docs/demo-data.md](docs/demo-data.md) | The seeded corridor and synthetic history |
| [docs/ml/REPRODUCIBILITY.md](docs/ml/REPRODUCIBILITY.md) | End-to-end ML pipeline |
| [ml/reports/](ml/reports) | Model card, comparisons, ablations, error analysis, model sizing |
| [backend/docs/API_REFERENCE.md](backend/docs/API_REFERENCE.md) | Generated endpoint reference |
| [backend/docs/AUTHENTICATION.md](backend/docs/AUTHENTICATION.md) | Roles, first-admin bootstrap, token lifecycle |
| [backend/docs/ARCHITECTURE.md](backend/docs/ARCHITECTURE.md) | Backend layering |
| [backend/docs/realtime-traffic.md](backend/docs/realtime-traffic.md) | Ingestion runner and simulator |
| [PROJECT_AUDIT_REPORT.md](PROJECT_AUDIT_REPORT.md) and the phase reports | Audit findings and how each was resolved |
