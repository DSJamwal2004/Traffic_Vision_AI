# PROJECT AUDIT REPORT — Traffic_Vision_AI

**Audit date:** 2026-11-30
**Repository:** `C:\Projects\Traffic_Vision_AI` (branch `main`, 403 tracked files per `.git/index`)
**Audit type:** Read-only, evidence-based technical audit. No source files were modified. This report is the only file written.

---

## 0. Audit Scope, Method and Limitations

### What was inspected
| Area | Inspected | Notes |
|---|---|---|
| Root docs, CI, `.gitignore`, `pytest.ini` | Yes | `README.md`, `.github/workflows/backend-ci.yml` |
| Backend (`backend/app/**`) | Yes, every module | main, core, dependencies, routers (13), services (16), repositories (8), models (8), schemas (14), ml (4), adapters |
| Alembic (`backend/alembic/**`) | Yes, all 10 revisions + `env.py` | Model/migration column parity checked by script |
| Backend tests (`backend/tests/**`) | Yes, all 61 files | Statically counted and reviewed; not executed (see below) |
| Backend docs (`backend/docs/*.md`) | Yes (except `ENGINEERING_DESIGN_V2.md`, skimmed by name only) | |
| Frontend (`frontend/src/**`, configs, e2e) | Yes, all source and test files | |
| ML (`ml/**`) | Yes: training, features, preprocessing, evaluation, adapters, model cards, reports, tests | Large `.npz`/raw data not opened |
| Model artifacts | `congestion_model_h15_v1.joblib` inspected at byte level; model cards for all 7 artifacts read | Speed/volume `.joblib` (19–37 MB) could not be copied (transfer timeout) |
| Reference spec | `docs/reference/AI_Smart Traffic Prediction & Congestion Management System.pdf` | Used to judge intended scope |
| Secrets | `backend/.env`, `frontend/.env` checked for presence/placeholder status only | **Values redacted** |

### What was executed
| Command | Environment | Result |
|---|---|---|
| `python -m compileall -q app alembic tests scripts` (backend) | Audit sandbox, Python 3.13 | **Passed** – no syntax errors |
| `python -m pytest ml/tests -q` (copy of `ml/`) | Audit sandbox, Python 3.13, scikit-learn 1.9.1, numpy 2.5.3 (**not** the pinned 1.5.2 / 1.26.4) | **77 passed, 5 skipped, 14 failed**. 12 failures = the large `.joblib` files were not present in the audit copy; 1 = artifact unpickling incompatible with sklearn 1.9.1 (environmental); 1 = `test_pune_leakage.py::test_session_boundary_isolation` hard-fails because it requires the network-downloaded `ml/data/raw/india/traffic.zip` (a genuine test-isolation defect, AUDIT-027) |
| Static scans (unused imports, broad `except`, TODO/FIXME, route inventory, frontend↔backend endpoint diff) | Custom scripts | Results cited inline |

### What could NOT be executed (and why)
- **Backend pytest suite** – FastAPI, SQLAlchemy, asyncpg, aiosqlite, passlib, python-jose are not installed in the audit sandbox, and the audit rules forbid installing packages. The shell on the project machine never finished provisioning during the audit.
- **Frontend `tsc`, `vitest`, `oxlint`, `vite build`, Playwright** – require `node_modules` on the project machine; shell unavailable.
- **Alembic migrations, database, running server, live UI** – no database or running services; migrations were analysed statically only.
- **Git history / working-tree status** – only `.git/HEAD` (branch `main`) and `.git/index` (tracked file list) could be read; `git log`/`git status` were unavailable.

> Anything described below as **Confirmed** was established by reading the code paths end-to-end (and, where noted, by execution). **Suspected** means strong code evidence but runtime behaviour not observed. **Unverified** means the concern cannot be settled without running the system.

---

## 1. Executive Summary

**Overall condition.** Traffic_Vision_AI is a well-organised, feature-rich **advanced prototype / portfolio-grade system**, not a production system. It has a cleanly layered FastAPI backend (router → service → repository), a coherent React 19 + TanStack Query SPA covering every module in the reference specification, an Alembic migration chain that matches the ORM models column-for-column, a reproducible offline ML pipeline with leakage tests and model cards, and a large test suite (378 backend test functions, 78 ML, 66 frontend).

**Important scope clarification.** Despite the name, the repository contains **no computer-vision component**: no video ingestion, frame processing, object detection or tracking (no OpenCV/YOLO/torch anywhere). "Cameras" are metadata records only. The "AI" is (a) tabular scikit-learn forecasting models trained on the US **PeMS08** freeway dataset and (b) a deterministic rule engine labelled "AI insights". All live traffic is produced by an in-process random-walk simulator. This matches the reference PDF (which never asks for computer vision) but not the project's name.

**Major strengths**
- Clear separation of concerns and consistent DI pattern in the backend.
- Model/migration parity (verified by script); sensible check constraints and indexes.
- Offline ML work is methodical: chronological splits, causal features, leakage tests, model cards, baselines.
- Frontend role-aware navigation, error boundaries, loading/error states, lazy-loaded routes.

**Most critical problems**
1. **The documented production deployment cannot work**: the frontend ignores `VITE_API_BASE_URL` and calls relative `/api/...` URLs, while `vercel.json` rewrites every path to `index.html` (AUDIT-001).
2. **There is no way to create an ADMIN or TRAFFIC_CONTROLLER user** (self-registration is hard-wired to PUBLIC_USER, the seed creates no users, no admin endpoint exists). Every administrative and operator workflow is unreachable on a fresh install (AUDIT-002).
3. **Live alert generation and demo seeding depend on a hard-coded user UUID** that does not exist on a fresh database, causing FK violations (AUDIT-003).
4. **Four analytics endpoints are unauthenticated**, one of which loads up to 1,000,000 rows into Python per request (AUDIT-004).
5. **The production ML models are being served out of distribution**: trained on 5-minute freeway data from California, served on 15-second simulated urban Pune data, with UTC calendar features, a constant segment id, and a 15-minute congestion classifier that uses absolute freeway speed thresholds (AUDIT-005/006/007). Predictions are technically produced but are not meaningful.
6. The default container configuration (`WEB_CONCURRENCY=2`) duplicates the in-process simulation loop (AUDIT-009).

**Production readiness:** **Not production-ready.** Suitable as a local demo once AUDIT-002/003 are worked around manually. Readiness for a hosted demo is blocked by AUDIT-001.

**Classification:** **Partially complete prototype** — functionally broad, integration-weak at the deployment, identity-provisioning and ML-serving boundaries.

---

## 2. Project Architecture

### 2.1 Actual technology stack
| Layer | Technology (from manifests) |
|---|---|
| Frontend | React 19.2, TypeScript ~6.0, Vite 8, Tailwind 4, TanStack Query 5, react-router 7, MapLibre GL 6, Recharts 3, react-hook-form; Vitest + Testing Library; Playwright (Edge only); oxlint |
| Backend | Python ≥3.11 (CI/Docker 3.12), FastAPI 0.115.6, Uvicorn 0.32.1, SQLAlchemy 2.0.36 (async), asyncpg 0.30, Alembic 1.14, Pydantic 2.10, passlib[bcrypt] 1.7.4 + bcrypt 4.0.1, python-jose 3.3.0, httpx |
| ML | scikit-learn 1.5.2, numpy 1.26.4, joblib (RandomForestRegressor ×6, HistGradientBoostingClassifier ×1) |
| Database | PostgreSQL 16 (prod/CI); SQLite in-memory (tests) |
| DevOps | Dockerfile (backend only), GitHub Actions (backend + ML tests, Docker build), Vercel (frontend, per docs), Render (backend, per docs) |

### 2.2 Directory structure (abridged)
```
Traffic_Vision_AI/
├── .github/workflows/backend-ci.yml
├── backend/
│   ├── app/{main.py, core/, dependencies/, routers/, services/, repositories/, models/, schemas/, ml/, adapters/, utils/}
│   ├── alembic/versions/ (0001…0008 → 3b8c7d3f099c → 0009)
│   ├── scripts/seed_demo.py
│   ├── tests/ (61 files)
│   ├── Dockerfile, entrypoint.sh, requirements.txt, pyproject.toml, uv.lock (stub)
│   └── docs/ (API_REFERENCE, ARCHITECTURE, AUTHENTICATION, …)
├── frontend/
│   ├── src/{api/, contexts/, components/, layouts/, pages/, __tests__/}
│   ├── e2e/smoke.spec.ts, playwright.config.ts, vercel.json, vite.config.ts
├── ml/{data/, preprocessing/, features/, training/, evaluation/, artifacts/, reports/, tests/}
└── docs/{deployment.md, demo-data.md, ml/REPRODUCIBILITY.md, reference/*.pdf}
```
Untracked local artefacts present on disk: `backend/.env`, `frontend/.env`, `backend/trafficvision.db` (12 KB SQLite file), `frontend/dist`, `frontend/playwright-report`, `frontend/test-results`, `backend/trafficvision_ai_backend.egg-info`, `.pytest_cache`, empty `logs/`. `.env` and `*.db` are correctly git-ignored.

### 2.3 Module responsibilities
| Module | Responsibility |
|---|---|
| `app/main.py` | App factory, lifespan (preload ML models, start simulation loop) |
| `app/core/` | Settings, async engine/session, security (bcrypt/JWT), middleware (CORS, request-id, logging), exception→HTTP mapping |
| `app/routers/` | 13 routers, 59 endpoints under `/api/v1` |
| `app/services/` | Business logic: auth, users, cameras, segments, readings, alerts, alert evaluator, incidents, notifications, predictions, routes, analytics, insights, simulated ingestion |
| `app/repositories/` | SQLAlchemy data access |
| `app/ml/` | Model registry (joblib loading), 44-feature runtime builder, inference engine |
| `app/adapters/maps_adapter.py` | OSRM client — **not wired anywhere** (dead code) |
| `ml/` | Offline data acquisition (PeMS08, Pune/Mendeley), preprocessing, feature building, training, evaluation, artifact packaging |
| `frontend/src/api/` | fetch client, query hooks, TS models |
| `frontend/src/pages/` | Dashboard, Traffic Explorer, Prediction Center, Route Intelligence, Alerts, Notifications, Analytics, Reports, Admin (Cameras/Segments/Routes) |

### 2.4 Architecture and data flow
```mermaid
flowchart LR
  subgraph FE[React SPA]
    Pages --> Hooks[TanStack Query hooks<br/>polling 5-30s]
    Hooks --> Client[fetch client<br/>relative /api/v1 URLs<br/>JWT in localStorage]
  end

  subgraph BE[FastAPI process]
    Routers --> Services --> Repos
    Services --> Engine[PredictionEngine]
    Engine --> Registry[ModelRegistry<br/>7 joblib models]
    Lifespan[lifespan] --> Sim[SimulatedTrafficProvider<br/>random walk, every 15s]
    Sim --> Ingest[TrafficIngestionService<br/>readings + STANDSTILL alerts]
    Evaluator[AlertEvaluatorService<br/>POST /readings only] --> Notif[NotificationService<br/>LogNotificationProvider]
    OSRM[OSRMAdapter]:::dead
  end

  DB[(PostgreSQL)]
  ML[ml/ offline pipeline<br/>PeMS08 → RF/HGB] -->|joblib artifacts baked into image| Registry

  Client -->|REST, dev: Vite proxy :3000→:8000<br/>prod: BROKEN, see AUDIT-001| Routers
  Repos --> DB
  Ingest --> DB
  classDef dead stroke-dasharray: 5 5,color:#999
```

**Integration architecture.** REST only (polling; no WebSocket/SSE). In development, Vite proxies `/api` to `localhost:8000`. The ML layer is in-process (no separate inference service). Predictions are created only on demand (`POST /predictions/segment/{id}/forecast`) or by the seed script — they are not produced by the live simulation. Notifications are delivered by a log-only provider.

### 2.5 Documentation vs. implementation (summary)
| Claim | Reality | Evidence |
|---|---|---|
| "Vision" / camera feeds | No video/CV code; cameras are coordinates + status | `app/models/camera.py`; repo-wide grep for cv2/yolo/torch/rtsp/video: no hits |
| `python seed.py` | File does not exist; actual script is `backend/scripts/seed_demo.py` | `README.md` §2, `docs/demo-data.md` |
| 11 cameras / 21 segments / 7 routes | Seed creates 10 / 20 / 6 | `scripts/seed_demo.py` `CAMERAS`, `SEGMENTS`, `ROUTES` |
| History generated with "sine waves" | Step-function profiles + uniform noise | `seed_demo.py` `generate_curve()` |
| `ml/` contains Jupyter notebooks | None present | `ml/` tree |
| Frontend reads `VITE_API_BASE_URL` | Never referenced in `src/` | AUDIT-001 |
| Analytics summary/history "any authenticated user" | No auth dependency | AUDIT-004 |
| Forecast "trains on last 90 days" (router docstring) | Uses pre-trained artifacts; no training at request time | `routers/predictions.py` `run_forecast` docstring vs `ml/prediction_engine.py` |
| ML metrics | `docs/ml/REPRODUCIBILITY.md` table disagrees with model cards (e.g., speed h30 MAE 2.76 vs 2.42; volume h15 R² 0.8872 vs 0.9729; congestion F1 66.05% vs 67.05%) | AUDIT-026 |
| Maps/traffic API integration (spec Milestone 2) | `OSRMAdapter` exists but is never injected | AUDIT-021 |

---

## 3. Implementation Status Matrix

| Module | Status | Current Implementation | Missing or Incomplete | Priority |
|---|---|---|---|---|
| Frontend/UI | Implemented but not verified (build/tests not run) | All spec modules have pages; role-aware nav; MapLibre map; charts; admin CRUD | API base URL unsupported (prod-blocking); `/profile` placeholder; public users see error tiles; client-side alert filtering; no real-time push | P0 (AUDIT-001), P2 rest |
| Backend | Partially implemented | 59 endpoints, layered architecture, centralized errors, health/readiness | User/role administration; maps integration unwired; duplicated alert pipelines; insight bugs; no rate limiting | P0/P1 |
| Authentication | Partially implemented | bcrypt, HS256 JWT, `require_role` RBAC, inactive-user check per request | No admin/operator provisioning; no refresh/revocation; password change w/o current password; no brute-force protection | P0 (AUDIT-002) |
| AI/ML | Partially implemented; integration **broken in meaning** | Offline pipeline + 7 pre-trained models served in-process | Domain mismatch, cadence mismatch, timezone mismatch, inconsistent congestion semantics, fake confidence; no monitoring; no computer vision | P1 |
| Database | Implemented but not verified (migrations not executed) | 9 tables via linear Alembic chain; FKs, checks, indexes | Retention/partitioning; one-active-alert constraint; reading de-dup; broken downgrade of notifications enum | P1/P2 |
| API Integration | Broken for documented deployment; works in local dev via proxy | Frontend↔backend endpoint names all match (verified by script) | Base URL; 403s surfaced as errors for PUBLIC_USER; unused endpoints (`/readings` GET, maps) | P0 |
| Testing | Implemented but not verified | 378 backend, 78 ML, 66 frontend test functions; 1 Playwright smoke | Tests run on SQLite (no FK enforcement, 5 Postgres-only tests skipped); frontend tests & e2e not in CI; e2e needs a non-existent admin | P1 |
| Deployment | Incomplete / blocked | Backend Dockerfile (non-root, healthcheck, migrations at start); CI builds image | Frontend deploy broken; no compose; unsafe worker default; test deps in image; no monitoring | P0/P1 |
| Security | Partially implemented | Hashing, RBAC on writes, generic 500s, CORS allow-list | Unauthenticated analytics + DoS vectors; weak-secret acceptance; docs always public; JWT in localStorage; outdated python-jose | P0/P1 |


---

## 4. Critical and Confirmed Issues

Issues are ordered by priority. Status meanings: **Confirmed** (code path fully traced, deterministic), **Suspected** (strong evidence, runtime not observed), **Unverified** (needs runtime).

### P0 — Critical

**Issue ID:** AUDIT-001
**Title:** Frontend cannot reach the backend in the documented production deployment
**Category:** UI / DevOps
**Severity:** Critical  **Status:** Confirmed
**Affected files:** `frontend/src/api/client.ts`, `frontend/src/api/queries.ts`, `frontend/src/api/auth.ts`, `frontend/vercel.json`, `frontend/.env.example`, `frontend/README.md`, `docs/deployment.md` §5–6
**Code evidence:** `client.ts:54` `response = await fetch(endpoint, config);` where every `endpoint` is a relative string such as `'/api/v1/analytics/summary'`. `VITE_API_BASE_URL` is not referenced anywhere in `frontend/src` (grep: 0 hits; only `VITE_MAP_STYLE_URL` is read). `vercel.json` rewrites `"/(.*)"` → `"/index.html"`.
**Problem:** The deployment guide puts the SPA on Vercel and the API on Render and instructs setting `VITE_API_BASE_URL`, but the code ignores it. In production, `/api/v1/...` is requested from the Vercel origin, rewritten to `index.html`, returned with HTTP 200, and `response.json()` throws a `SyntaxError`.
**Impact:** Login and every page fail in the documented deployment. CORS configuration on the backend is never exercised. Only the local Vite-proxy setup works.
**Root cause:** The base URL was documented but never implemented; the dev proxy masked it.
**Recommended fix:** Add `const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''` and prefix in `fetchClient`; or add a Vercel rewrite `/api/(.*)` → `https://<backend>/api/$1` *before* the SPA fallback. Also treat non-JSON 2xx responses as errors in `fetchClient`.
**Dependencies:** None.
**Verification:** `vite build` with `VITE_API_BASE_URL` set; deploy preview; network tab shows requests to the backend origin; Playwright smoke against the preview.

---

**Issue ID:** AUDIT-002
**Title:** No mechanism exists to create ADMIN or TRAFFIC_CONTROLLER accounts
**Category:** Backend / Security
**Severity:** Critical  **Status:** Confirmed
**Affected files:** `backend/app/services/auth_service.py`, `backend/app/routers/users.py`, `backend/scripts/seed_demo.py`, `frontend/e2e/smoke.spec.ts`, `docs/deployment.md` §16
**Code evidence:** `auth_service.py:67` `role=UserRole.PUBLIC_USER,  # All self-registrations default to PUBLIC_USER`. `routers/users.py` exposes only `GET/PUT /users/me`. `seed_demo.py` contains no `User(` construction. Repo-wide search for an admin bootstrap (CLI, script, env var, SQL) found nothing. `e2e/smoke.spec.ts` logs in as `admin@trafficvision.ai`, a user nothing creates.
**Problem:** After a clean install, every account is PUBLIC_USER. Camera/segment/route administration, alert management, incidents, forecasting, reports and trends (all `require_role(ADMIN|TRAFFIC_CONTROLLER)`) are unreachable. The spec's "Admin authentication" and "Traffic operator login" cannot be demonstrated. The post-deployment smoke test in `docs/deployment.md` ("Register a new account and login") cannot reach any operator feature.
**Impact:** Core operator/admin workflows are blocked; the only workaround is manual SQL `UPDATE users SET role=...`.
**Root cause:** Identity provisioning was never designed beyond self-registration.
**Recommended fix:** (1) An idempotent bootstrap command, e.g. `python -m app.scripts.create_admin --email ... --password-stdin`, or env-driven first-admin creation at startup (`BOOTSTRAP_ADMIN_EMAIL`/`_PASSWORD`, only when no admin exists). (2) ADMIN-only `GET/PATCH /users` to list users, change role, deactivate. (3) Make the seed create demo users with documented credentials for demo environments only.
**Dependencies:** Required before AUDIT-003's notification fix (recipients must exist).
**Verification:** Fresh DB → bootstrap → login as admin → admin pages work; RBAC tests for the new endpoints; Playwright smoke passes.

---

**Issue ID:** AUDIT-003
**Title:** Hard-coded admin UUID causes FK violations in live alerting and demo seeding
**Category:** Backend / Database
**Severity:** Critical (for the demo use case) / High overall  **Status:** Confirmed (code path); runtime failure depends on DB contents
**Affected files:** `backend/app/services/ingestion_service.py`, `backend/scripts/seed_demo.py`
**Code evidence:** `ingestion_service.py:86` and `seed_demo.py:338`: `admin_id = uuid.UUID('4cb9a4fe-f6d7-4838-9b66-005603b4653f')`, used as `Notification.recipient_user_id` (FK → `users.id`, `models/notification.py`).
**Problem:** On any database where that exact UUID is not a user (every fresh install, since nothing creates it — AUDIT-002):
- Simulation: readings commit first; then the alert + notification commit raises `IntegrityError`; the loop logs and continues. **No live STANDSTILL alert is ever persisted**, and every tick containing a standstill logs a traceback.
- Seed: predictions, alerts and notifications are flushed in one session and committed together (`seed_demo.py` step 5). If any segment's latest reading is HEAVY/STANDSTILL at seed time, the final commit fails, **discarding all generated predictions and alerts**, and the script exits with an uncaught exception after readings were already inserted.
**Impact:** The Alerts workspace, notifications and dashboard alert panel are empty in the demo; seed output is non-deterministic in practice (depends on the UTC time it runs).
**Root cause:** Development-time shortcut ("Based on previous context") bypassing `NotificationService`, which already resolves recipients by role.
**Recommended fix:** Route ingestion alerts through `AlertEvaluatorService`/`NotificationService.generate_notifications_for_alert()` (recipients = all ADMIN/TC users). Commit predictions and alerts in separate transactions in the seed.
**Dependencies:** AUDIT-002 (so recipients exist), AUDIT-010.
**Verification:** Integration test on PostgreSQL (FK enforced) with ingestion producing STANDSTILL; assert alert + one notification per ADMIN/TC.

---

**Issue ID:** AUDIT-004
**Title:** Unauthenticated analytics endpoints, including unbounded heavy queries
**Category:** Security / Backend / Performance
**Severity:** Critical  **Status:** Confirmed
**Affected files:** `backend/app/routers/analytics.py`, `backend/app/services/analytics_service.py`, `backend/app/repositories/reading_repository.py`, `backend/docs/API_REFERENCE.md`
**Code evidence:** `analytics.py:35` `/summary`, `:43` `/congestion-heatmap`, `:51` `/peak-hours`, `:61` `/segments/{segment_id}/history` declare no `get_current_user`/`require_role` dependency, and the router (`:32`) has no router-level dependency. `API_REFERENCE.md:1067,1129` documents them as "Accessible by any authenticated user". `analytics_service.py:136-141` loads `limit=1000000` ORM rows and buckets them in Python; the 90-day guard only applies when *both* `from_dt` and `to_dt` are supplied. `get_peak_hour_averages` has no default range → `date_trunc` aggregation over the entire readings table. Existing test `test_analytics_router.py::test_get_summary` calls the endpoint without auth and asserts 200, so the gap is locked in by tests.
**Problem / Impact:** Anyone on the internet can read operational traffic data and trigger full-table scans / million-row materialisations. With the simulation on, a segment accumulates ~5,760 readings/day; a single unauthenticated `history` request after a few months loads hundreds of thousands of ORM objects. This is a straightforward DoS vector.
**Root cause:** Auth dependency omitted when these endpoints were added; tests were written to match.
**Recommended fix:** Add `dependencies=[Depends(get_current_user)]` at router level (or decide explicitly which endpoints are public and document it). Do bucketing in SQL (`date_bin`/`date_trunc` + `GROUP BY`), require or default a bounded window (e.g., last 24 h), cap ranges regardless of which bound is provided, and bound `bucket_minutes` via `Query`.
**Dependencies:** None.
**Verification:** Unauthenticated requests → 401; load test history endpoint with 1M readings; query plan uses `ix_traffic_readings_segment_recorded`.

---

### High and Medium severity (assigned priorities are listed in §14 and in the count table at the end)

**Issue ID:** AUDIT-005
**Title:** Training/serving skew — live readings every 15 s fed to models that expect 5-minute steps
**Category:** AI
**Severity:** High  **Status:** Confirmed
**Affected files:** `backend/app/ml/feature_engineering.py`, `backend/app/services/prediction_service.py`, `backend/app/main.py`, `backend/app/core/config.py`
**Code evidence:** `feature_engineering.py:215` `window_readings = sorted_readings[-REQUIRED_LOOKBACK_STEPS:]` (12 most recent rows, no resampling, no gap check); features are named `speed_t_minus_5m … _60m`. Simulation interval default `traffic_simulation_interval_seconds=15` (`config.py`). Seed uses 5-minute steps.
**Problem:** With ingestion enabled, the "60-minute lookback" is actually the last ~2.75 minutes; with ingestion disabled and stale data, the window can span arbitrary gaps (e.g., days). All lag, rolling and delta features are mis-specified, so forecasts are unreliable without any error being raised.
**Impact:** Silent garbage-in predictions in exactly the mode the demo is meant to show.
**Root cause:** Feature builder assumes evenly-spaced 5-minute data; no time-based resampling.
**Recommended fix:** Resample readings to 5-minute buckets (SQL `date_bin('5 minutes', …)` average) for the last 60 minutes; require 12 non-empty buckets ending within N minutes of now, otherwise return a clear "insufficient recent data" error.
**Dependencies:** None.
**Verification:** Unit test: 240 readings at 15 s produce the same feature vector as their 5-minute aggregates; test that a 3-day gap is rejected.

---

**Issue ID:** AUDIT-006
**Title:** Production models are out-of-domain for the served data (PeMS08 freeway → simulated Pune urban corridor)
**Category:** AI
**Severity:** High  **Status:** Confirmed (by artifacts and code); impact magnitude Unverified (no labelled Pune ground truth)
**Affected files:** `ml/artifacts/model_card_*.json`, `ml/reports/model_card.md`, `ml/data/dataset_metadata.json`, `backend/app/services/prediction_service.py`, `backend/app/ml/feature_engineering.py`, `backend/scripts/seed_demo.py`
**Code evidence:**
- All 7 artifacts: `"dataset_name": "pems08_canonical"`; PeMS08 mean speed 102.6 km/h, mean volume 230.7 veh/5 min, mean occupancy 6.5 % (`dataset_metadata.json`).
- The project's own model card (`ml/reports/model_card.md` §5): *"For heterogeneous urban mixed-traffic environments (e.g. Pune dataset), distinct domain-adapted models are required."*
- Served segments have 40–80 km/h limits; seed volumes are `v × speed_limit × 15` (up to ~1,000+/5 min) and **no `occupancy_percent`** (→ 0.0 for all 5 occupancy features).
- `prediction_service.py:220` `segment_id_int=0` for every segment (feature #1 was PeMS sensor id 0–169).
- Calendar features use `recorded_at` in **UTC** (`feature_engineering.py:222`), while Pune local time is UTC+05:30; PeMS timestamps were local time labelled `Z`. Rush-hour/hour-of-day features are shifted by 5.5 h. The seed's diurnal curves are also keyed on UTC hours (`seed_demo.py:264-265`), so "08–11 rush" occurs at 13:30–16:30 IST.
- The Pune models trained in `ml/training/pune_runner.py` are **not packaged or served**.
**Impact:** Forecast speed/volume/congestion values have no validated relationship to the served corridor. Displayed metrics (MAE 1.92 km/h, R² 0.87) do not apply.
**Recommended fix:** Short term — label forecasts as "demo / freeway-trained" in UI and API; convert timestamps to the segment's local timezone before feature extraction; impute occupancy explicitly or train without it. Medium term — train on data that matches the served domain (the Pune dataset, or simulated data from the same generator), map segment ids consistently, and add a drift check comparing input feature distributions to the training card.
**Dependencies:** AUDIT-005.
**Verification:** Backtest on held-out seeded/simulated data with known future values; compare to persistence baseline.

---

**Issue ID:** AUDIT-007
**Title:** Inconsistent congestion semantics across horizons; 15-minute classifier cannot output LIGHT and ignores speed limits
**Category:** AI / Backend
**Severity:** High  **Status:** Confirmed (byte-level inspection of the artifact)
**Affected files:** `backend/app/ml/prediction_engine.py`, `ml/training/congestion_classifier.py`, `ml/evaluation/metrics.py`, `ml/artifacts/congestion_model_h15_v1.joblib`
**Code evidence:** `prediction_engine.py:122` uses the HGB classifier for h=15, else `classify_congestion(speed, speed_limit)` (ratio of the posted limit, 5 classes). The classifier's `classes_` (read from the artifact) are `['FREE_FLOW','HEAVY','MODERATE','STANDSTILL']`; labels were derived from absolute freeway thresholds (`metrics.py`: free-flow ≥ 80, moderate ≥ 50, heavy ≥ 25 km/h).
**Problem:** A 50 km/h urban road flowing at its limit is labelled MODERATE/HEAVY at 15 min but FREE_FLOW at 30/60 min. LIGHT is impossible at 15 min. Live readings use a density-based scale (`traffic_provider.py:_determine_congestion`), a third definition.
**Impact:** Contradictory forecasts on the same screen; systematic over-reporting of congestion on roads ≤ 50 km/h (most seeded segments); insight rules that key on predicted HEAVY fire spuriously.
**Recommended fix:** Define one congestion taxonomy (preferably speed/limit ratio) and use it for simulation, labels, classifier training and inference; retrain the classifier on ratio-based labels with all five classes, or drop it and derive class from the speed forecast at all horizons.
**Dependencies:** AUDIT-006.
**Verification:** Unit test that identical predicted speeds yield identical classes at all horizons.

---

**Issue ID:** AUDIT-008
**Title:** `confidence_score` is a per-horizon constant derived from offline R², not a prediction confidence
**Category:** AI
**Severity:** Medium  **Status:** Confirmed
**Affected files:** `backend/app/ml/prediction_engine.py:131-132`
**Code evidence:** `r2_map = {15: 0.8663, 30: 0.7648, 60: 0.6497}`; `confidence = 0.3 + r2 * 0.65`.
**Problem / Impact:** Every 15-minute prediction reports 0.8631 regardless of input. Users and insight rules may treat it as per-prediction certainty. Combined with AUDIT-006 this overstates reliability.
**Recommended fix:** Use `predict_proba` max for the classifier, and tree-variance (spread of per-estimator predictions) or quantile models for regression; or rename the field to `model_quality_score` and document it.
**Verification:** Confidence varies across inputs; calibration plot on held-out data.

---

**Issue ID:** AUDIT-009
**Title:** Container default runs the simulation loop in two worker processes
**Category:** DevOps / Backend
**Severity:** High  **Status:** Confirmed
**Affected files:** `backend/entrypoint.sh:16`, `backend/app/main.py:104-108`, `docs/deployment.md` §14
**Code evidence:** `--workers "${WEB_CONCURRENCY:-2}"`; each worker runs `lifespan` and starts its own `run_ingestion_loop()` when `TRAFFIC_INGESTION_ENABLED=true`.
**Problem:** Two independent random walks write readings for the same segments; each process independently checks for active alerts (no DB uniqueness, AUDIT-025), so duplicate alerts are possible. The documentation warns to set `WEB_CONCURRENCY=1`, but the default is unsafe and nothing enforces it.
**Impact:** Duplicated/contradictory telemetry (two readings per tick with different values), inflated table growth, duplicate alerts.
**Recommended fix:** Move ingestion to a separate process (a `worker` entrypoint) or guard it with a PostgreSQL advisory lock so exactly one loop runs; default `WEB_CONCURRENCY` to 1 when ingestion is enabled.
**Verification:** Start with 2 workers; assert exactly one reading per segment per tick.

---

**Issue ID:** AUDIT-010
**Title:** Two divergent alerting pipelines with different rules
**Category:** Backend
**Severity:** Medium  **Status:** Confirmed
**Affected files:** `backend/app/services/ingestion_service.py`, `backend/app/services/alert_evaluator.py`, `backend/app/services/reading_service.py`
**Code evidence:** Simulation path (`ingestion_service.py:65-86`): STANDSTILL only → CRITICAL; auto-resolves when FREE_FLOW/LIGHT/MODERATE; notifications via hard-coded UUID. Manual `POST /readings` path (`alert_evaluator.py:42`): HEAVY → HIGH, STANDSTILL → CRITICAL, escalation, notifications to all ADMIN/TC, **never auto-resolves**.
**Impact:** Identical traffic produces different alerts depending on source; alerts created by the evaluator stay ACTIVE forever unless closed manually.
**Recommended fix:** Make `TrafficIngestionService` call `AlertEvaluatorService` per reading and add resolution logic there.
**Dependencies:** AUDIT-003.
**Verification:** Same reading sequence through both paths yields identical alert history.

---

**Issue ID:** AUDIT-011
**Title:** Escalation and incident-update notifications are silently suppressed
**Category:** Backend
**Severity:** Medium  **Status:** Confirmed
**Affected files:** `backend/app/services/notification_service.py:44`, `alert_evaluator.py` (escalation branch), `incident_service.py` (update branch); migration `0009` unique `(recipient_user_id, alert_id)`
**Problem:** On escalation (HIGH → CRITICAL) or incident update, `generate_notifications_for_alert(alert)` is called with the **same alert id**; the idempotency check finds the earlier notification and `continue`s. The DB unique constraint would reject it anyway.
**Impact:** Operators are never told that an alert became critical — the exact case notifications matter most.
**Recommended fix:** Key notifications on (alert_id, recipient, event_type/severity) or store notification events separately from alerts.
**Verification:** Test: create HIGH, escalate to CRITICAL → two notifications per recipient.

---

**Issue ID:** AUDIT-012
**Title:** Insight rule engine uses wrong trend hour and counts resolved alerts as active
**Category:** Backend / AI
**Severity:** Medium  **Status:** Confirmed
**Affected files:** `backend/app/services/insight_service.py:85, 92`
**Code evidence:** `latest_trend = trends.hourly_trends[0]` — `hourly_trends` is built for `hour in range(24)`, so index 0 is always **00:00 UTC**, not "the last hour" as the evidence text claims. `active_alerts = await self._alert_repo.get_all(segment_id=segment_id)` has no `status=ACTIVE` filter, so resolved/dismissed CRITICAL alerts still trigger "CRITICAL alert active" insights (highest-ranked rule).
**Impact:** "AI insights" and the AI report are wrong in a way that looks authoritative.
**Recommended fix:** Select the trend entry for the current hour; pass `status=AlertStatus.ACTIVE`.
**Verification:** Unit tests with a resolved critical alert and with trends at non-zero hours.

---

**Issue ID:** AUDIT-013
**Title:** Migration downgrade leaves `notification_status` enum behind; documented reset procedure fails
**Category:** Database
**Severity:** Medium  **Status:** Confirmed (by static analysis; not executed)
**Affected files:** `backend/alembic/versions/3b8c7d3f099c_add_notifications.py:29, 43`, `docs/demo-data.md` "Resetting the Dataset"
**Problem:** `upgrade()` creates a PostgreSQL ENUM implicitly via `sa.Enum(..., name='notification_status')`; `downgrade()` only drops the table. Re-running `upgrade head` after `downgrade base` (the documented reset) fails with "type notification_status already exists". All other enum-creating migrations drop their types explicitly.
**Recommended fix:** Add `sa.Enum(name='notification_status').drop(op.get_bind(), checkfirst=True)` to the downgrade (new migration if already applied in shared environments).
**Verification:** CI step: `alembic upgrade head && alembic downgrade base && alembic upgrade head`.

---

**Issue ID:** AUDIT-014
**Title:** Unbounded `traffic_readings` growth and full-table window functions on hot polling paths
**Category:** Database / Performance
**Severity:** High  **Status:** Confirmed (query shape); latency Unverified
**Affected files:** `backend/app/repositories/reading_repository.py` (`get_latest_per_segment`, `count_by_congestion_level`, `get_hourly_averages`), `frontend/src/api/queries.ts` (heatmap 15 s, summary 30 s polling)
**Problem:** `get_latest_per_segment` and `count_by_congestion_level` compute `row_number() OVER (PARTITION BY segment_id ORDER BY recorded_at DESC)` over **all** readings (no time predicate) — every 15 s per open dashboard, plus unauthenticated (AUDIT-004). With simulation on: 20 segments × 4 readings/min ≈ 115k rows/day ≈ 42M rows/year; there is no retention, roll-up, or partitioning.
**Impact:** Dashboard latency grows linearly with history; database cost and storage grow without bound.
**Recommended fix:** Use `DISTINCT ON (segment_id) … ORDER BY segment_id, recorded_at DESC` or a `LATERAL … LIMIT 1` per segment (index-backed), or maintain a `segment_current_state` table updated on ingest. Add retention (raw 30 days) and 5-minute/hourly roll-up tables; consider time partitioning (native partitions or TimescaleDB).
**Verification:** `EXPLAIN ANALYZE` with 10M rows; p95 dashboard query time.

---

**Issue ID:** AUDIT-015
**Title:** Insecure defaults and missing production guards
**Category:** Security
**Severity:** High  **Status:** Confirmed
**Affected files:** `backend/app/core/config.py:49`, `backend/app/main.py:143-144`, `backend/app/core/database.py:51`, `backend/requirements.txt`, `backend/.env` (local)
**Evidence and problems:**
- `jwt_secret_key` only enforces `min_length=32`; the documented placeholder (`CHANGE_ME_…`, 56 chars) passes. The local `backend/.env` currently uses that placeholder value (value redacted). No check rejects it when `APP_ENV=production`.
- `/docs`, `/redoc` and `/api/v1/openapi.json` are always exposed.
- `DEBUG=true` turns on SQL echo (`database.py:51`), logging every statement and bound parameter.
- No rate limiting or lockout on `/auth/login` or `/auth/register` (unauthenticated account creation is unlimited).
- `python-jose==3.3.0` is unmaintained and has published advisories (e.g., CVE-2024-33663 algorithm confusion, CVE-2024-33664 JWE decompression DoS). Exploitability here is limited because `algorithms=[settings.jwt_algorithm]` is pinned to HS256 — classify as dependency hygiene; confirm with `pip-audit`.
- `allow_credentials=True` in CORS is unnecessary for bearer tokens.
**Recommended fix:** Pydantic validator rejecting placeholder/low-entropy secrets in production; disable docs in production or protect them; never enable SQL echo outside development; add rate limiting (e.g., `slowapi` or edge/WAF rules); migrate to `PyJWT`; set `allow_credentials=False`.
**Verification:** Startup fails in production with placeholder secret; `/docs` returns 404 in production; 429 after N failed logins.

---

**Issue ID:** AUDIT-016
**Title:** Account-security gaps (password change, enumeration, token storage, revocation)
**Category:** Security
**Severity:** Medium  **Status:** Confirmed
**Affected files:** `backend/app/services/user_service.py:62-63`, `backend/app/services/auth_service.py:97`, `frontend/src/api/auth-storage.ts`
**Problems:** `PUT /users/me` changes the password without the current password (a stolen token becomes a permanent account takeover). Existing tokens stay valid after a password change (no token version/`iat` check). Login skips bcrypt when the email does not exist, despite the comment claiming constant time → timing-based email enumeration (registration's 409 also discloses existence). JWT stored in `localStorage` is readable by any XSS. 30-minute tokens with no refresh flow force frequent re-login. bcrypt silently truncates passwords > 72 bytes while the schema allows 128 chars.
**Recommended fix:** Require `current_password`; add `token_version` (or `password_changed_at`) checked in `get_current_user`; run a dummy `verify_password` when the user is missing; consider httpOnly cookie + CSRF protection, or keep localStorage with a strict CSP; cap password at 72 bytes or pre-hash.
**Verification:** Tests for each behaviour.

---

**Issue ID:** AUDIT-017
**Title:** Backend tests run on SQLite and cannot catch PostgreSQL-specific defects
**Category:** Testing
**Severity:** High  **Status:** Confirmed
**Affected files:** `backend/tests/conftest.py:26`, `.github/workflows/backend-ci.yml`, `backend/tests/test_analytics/test_analytics_router.py:75,96,106,120`, `backend/tests/test_readings/test_reading_repository.py:153`, `backend/tests/test_traffic_ingestion.py`
**Problem:** All tests use `sqlite+aiosqlite:///:memory:`. SQLite does not enforce FKs by default (so AUDIT-003 passes tests), has no `date_trunc` (5 tests skipped: peak hours, trends, full report, hourly averages), no native enums and no `SELECT … FOR UPDATE`. CI starts a PostgreSQL service and runs migrations against it, but pytest ignores it. `test_traffic_ingestion_service_creates_readings` asserts that the provider returns readings, not that rows were persisted. Frontend unit tests, `tsc`, lint and the Playwright test are not run in CI at all.
**Recommended fix:** Point the test fixture at the CI PostgreSQL (transaction-per-test rollback), un-skip the Postgres-only tests, and add a frontend CI job (`npm ci && npx tsc --noEmit && npm run lint && npm test -- --run && npm run build`).
**Verification:** CI shows 0 skipped Postgres tests; an FK-violation regression test fails before AUDIT-003 is fixed.

---

**Issue ID:** AUDIT-018
**Title:** Active-alert views filter client-side from the latest 100 alerts
**Category:** UI / Backend
**Severity:** Medium  **Status:** Confirmed
**Affected files:** `frontend/src/api/queries.ts` (`useAlerts`), `frontend/src/pages/Dashboard/ActiveAlertsPanel.tsx:36`, `frontend/src/pages/TrafficExplorer/SegmentDetail/OperationsPanel.tsx:13`, `backend/app/services/analytics_service.py` (`get_ai_report` → `alert_repo.get_all(status=ACTIVE)` default limit 100)
**Problem:** `GET /alerts` (default `limit=100`, newest first) is fetched without `status=ACTIVE`, then filtered in the browser. Once > 100 alerts exist (inevitable with simulation auto-resolve churn), older but still-active alerts disappear from the dashboard. The backend already supports `status` filtering.
**Recommended fix:** Pass `status=ACTIVE` server-side; return total counts; paginate the Alerts workspace.

---

**Issue ID:** AUDIT-019
**Title:** PUBLIC_USER dashboards call operator-only endpoints and show error tiles
**Category:** UI
**Severity:** Low  **Status:** Confirmed
**Affected files:** `frontend/src/pages/Dashboard/InsightsPanel.tsx`, `frontend/src/pages/TrafficExplorer/SegmentDetail/OperationsPanel.tsx`, `frontend/src/api/queries.ts` (`useInsights`); backend `routers/insights.py` (`require_role(TC, ADMIN)`)
**Problem:** `useInsights` is enabled for all roles; for PUBLIC_USER it returns 403, is retried once, and renders "Insight unavailable / Retry".
**Recommended fix:** Gate the hook with `enabled: !!segmentId && isOperator` and hide the panel, as already done in `TrendsPanel.tsx`.

---

**Issue ID:** AUDIT-020
**Title:** Profile management page is a placeholder
**Category:** UI
**Severity:** Low  **Status:** Confirmed
**Affected files:** `frontend/src/App.tsx:59`
**Problem:** `/profile` renders `Profile View (Placeholder)` although `GET/PUT /users/me` exist and the spec lists "Profile management".
**Recommended fix:** Implement profile view/edit (with current-password requirement after AUDIT-016).

---

**Issue ID:** AUDIT-021
**Title:** Maps / traffic-API integration exists only as dead code
**Category:** Backend
**Severity:** Medium  **Status:** Confirmed
**Affected files:** `backend/app/adapters/maps_adapter.py`, `backend/app/core/config.py` (`maps_provider_url`, `maps_api_key`), `backend/app/dependencies/routes.py`
**Problem:** `OSRMAdapter` is never imported outside its module and tests; `RouteService` is constructed without it. Route travel time uses straight-line-×1.3 lengths from the seed. Spec Milestone 2 requires "Integrate maps and traffic APIs".
**Recommended fix:** Either wire OSRM for route geometry/free-flow duration (with caching and the existing timeout handling) or remove the adapter and config and document the limitation.

---

### Medium and Low severity

**Issue ID:** AUDIT-022
**Title:** Request amplification and inefficient patterns on authenticated endpoints
**Category:** Backend / Performance
**Severity:** Medium  **Status:** Confirmed
**Evidence:** `routers/routes.py:43` `compare_routes` accepts an unbounded `route_ids` list (each id → ~4 queries); `analytics_service.py:408` AI report calls `generate_segment_insight` sequentially for up to 10 segments, each issuing ~6–10 queries plus nested route comparisons (≈100+ queries per request); `prediction_service.py:37,188` fetches 2,000 readings to use 12; `PredictionEngine.predict_forecast` runs CPU-bound scikit-learn inference synchronously inside an `async` handler (blocks the event loop; RF with 50 trees × depth 16 per call); `notifications/me` has no upper bound on `limit`.
**Fix:** Cap list sizes with `Query(max_length=…)`/`le=`; batch insight inputs; fetch only the last 60 minutes; offload inference with `run_in_threadpool`; bound `limit`.

**Issue ID:** AUDIT-023
**Title:** Camera delete swallows every exception in the "in use" check
**Category:** Backend / Database  **Severity:** Medium  **Status:** Confirmed
**Evidence:** `services/camera_service.py:227` `except Exception` logs at DEBUG and proceeds with deletion for any error other than `CameraInUseError` (including connection errors), justified by "table does not exist yet (Module 1 tests)".
**Fix:** Remove the broad except; the table always exists after migrations.

**Issue ID:** AUDIT-024
**Title:** Route integrity not enforced (distance, contiguity, ordering)
**Category:** Database / Backend  **Severity:** Low  **Status:** Confirmed
**Evidence:** `route_service.create_route` stores user-supplied `total_distance_km`; adding/removing segments never recalculates it; no check that consecutive segments connect (end_point → start_point) or that a segment is not repeated in a route (no unique `(route_id, segment_id)`).
**Fix:** Derive distance from segments; validate contiguity; add unique constraint.

**Issue ID:** AUDIT-025
**Title:** No database-level de-duplication for active alerts or readings
**Category:** Database  **Severity:** Medium  **Status:** Confirmed (schema) / Suspected (race occurrence)
**Evidence:** `AlertEvaluatorService`/`IncidentService` use `get_active_for_segment_and_type(for_update=True)`; `SELECT … FOR UPDATE` cannot lock a row that does not exist, so two concurrent requests can both insert. No partial unique index on `alerts(segment_id, alert_type) WHERE status='ACTIVE' AND deleted_at IS NULL`; no unique `(segment_id, recorded_at)` on readings. Unhandled `IntegrityError` would surface as generic 500s (no handler exists).
**Fix:** Add the partial unique index and catch `IntegrityError` → treat as "already exists"; add reading uniqueness or idempotency keys for ingestion.

**Issue ID:** AUDIT-026
**Title:** Documentation drift and inconsistent ML metrics
**Category:** Documentation / AI  **Severity:** Low  **Status:** Confirmed
**Evidence:** See §2.5. Additionally `model_card_congestion_model_h15_v1.json` reports **identical** `validation_metrics` and `test_metrics` to two decimals (Suspected copy of validation into test). `model_card_*.json` shows `train_samples: 300000` while `ml/reports/model_card.md` says 2,122,110 training samples (sub-sampling not documented). `pune_model_comparison.md` reports MAE values of ~465,000 "vehicles" per 15 min, implying a unit/scale error in the Pune targets (Suspected).
**Fix:** Generate docs tables from model cards; re-evaluate the classifier on the test split; audit Pune target units.

**Issue ID:** AUDIT-027
**Title:** ML test suite depends on a network download
**Category:** Testing  **Severity:** Low  **Status:** Confirmed (executed)
**Evidence:** `ml/tests/test_pune_leakage.py::test_session_boundary_isolation` fails with `FileNotFoundError: ml/data/raw/india/traffic.zip`; sibling tests skip in the same situation. CI downloads from data.mendeley.com before running ML tests.
**Fix:** Use the committed `ml/data/sample/india/pune_sample.csv` fixture or `pytest.skip` consistently.

**Issue ID:** AUDIT-028
**Title:** Dependency and artifact management weaknesses
**Category:** DevOps  **Severity:** Low  **Status:** Confirmed
**Evidence:** `requirements.txt` mixes test tooling (pytest, aiosqlite) into the production image; `uv.lock` is a 153-byte stub with no resolved packages; ~185 MB of `.joblib` models committed directly to git (no LFS / artifact store); no separate ML requirements; `.gitignore` does not cover `frontend/playwright-report`, `frontend/test-results`, `backend/*.egg-info` is covered but present on disk.
**Fix:** Split `requirements.txt` / `requirements-dev.txt`; generate a real lock (uv/pip-tools); move models to Git LFS or a release artifact; ignore Playwright outputs.

**Issue ID:** AUDIT-029
**Title:** Unvalidated `X-Request-ID` echoed into logs and responses
**Category:** Security  **Severity:** Low  **Status:** Confirmed
**Evidence:** `core/middleware.py:40` accepts any client-provided header value.
**Fix:** Accept only UUID-shaped values ≤ 64 chars; otherwise generate.

**Issue ID:** AUDIT-030
**Title:** Model registry partial initialisation is silent; health checks ignore models
**Category:** AI / Reliability  **Severity:** Medium  **Status:** Confirmed
**Evidence:** `model_registry.py:57-62` assigns `cls._instance` *before* `load_all_models()`; if loading fails midway, later `get_instance()` calls return a partially loaded registry with no error. `main.py` only logs a warning at startup. A missing horizon then raises `KeyError` in `predict_forecast`, which `run_forecast` does not catch → 500. `/health/ready` checks only the database.
**Fix:** Assign the instance only after successful load; expose model status (loaded versions, sklearn version) in `/health/ready`; fail fast in production if models are missing.

---

## 5. Frontend and UI/UX Findings

### 5.1 Architecture and code quality
- **Structure is sound.** Pages are lazy-loaded per workspace (`App.tsx`), wrapped in an `ErrorBoundary` + `Suspense`. Data access is centralised in `api/queries.ts` (TanStack Query hooks) over a thin `fetch` client (`api/client.ts`). Auth state lives in `contexts/AuthContext.tsx` with an event emitter to break the client↔context cycle — a good pattern.
- **Type safety:** TS models in `api/models.ts` are hand-written mirrors of backend schemas; there is no code generation from `/api/v1/openapi.json`, so drift is possible. `fetchClient` returns `null as unknown as T` for 204 and uses `any` for errors.
- **Error handling:** 401 triggers a global logout only if a token existed (prevents loops). A 2xx non-JSON response is not handled (root of AUDIT-001's symptom).
- **Forms:** `react-hook-form` is a dependency; Admin forms (`CameraForm`, `SegmentForm`, `RouteForm`) exist. Login/Register use local `useState`.
- **Dead code:** `usePredictions` hook (unused; it also calls `/api/v1/predictions` without the trailing slash the backend route has, which would trigger a 307 redirect); `src/assets/react.svg`, `vite.svg` (template leftovers).

### 5.2 Functional correctness
| Finding | Evidence | Status |
|---|---|---|
| Backend unreachable in prod build | AUDIT-001 | Confirmed |
| No way to log in as an operator/admin on fresh install | AUDIT-002 | Confirmed |
| Active alerts derived from latest 100 of all alerts | AUDIT-018 | Confirmed |
| PUBLIC_USER sees "Insight unavailable" on Dashboard / Traffic Explorer | AUDIT-019 | Confirmed |
| `/profile` placeholder | AUDIT-020 | Confirmed |
| Peak-hour chart labels only by time-of-day (`toLocaleTimeString`) while backend returns per-date hourly buckets → repeated "08:00" labels for multi-day ranges | `pages/Analytics/PeakHoursPanel.tsx:40-42`, `PeakHourRead.hour: datetime` | Suspected (not rendered) |
| Segment history requested with no date range → backend loads entire history (AUDIT-004) | `queries.ts` `useSegmentHistory` | Confirmed |
| Endpoint names match backend for all 40 frontend URL patterns (scripted diff) | `api/queries.ts`, `api/auth.ts` vs `backend/app/routers` | Confirmed OK |
| Frontend never calls `/readings`, manual prediction lifecycle (`POST /predictions/`, `/complete`, `/fail`, `DELETE`), `GET /cameras/{id}` | scripted diff | Informational (unused API surface) |

### 5.3 Visual design, usability, accessibility (static review only — UI not rendered)
- Consistent dark Tailwind theme, shared `Card`/`Badge`/`Skeleton`/`ErrorState`/`ConfirmDialog` primitives; responsive grid breakpoints (`lg:grid-cols-3`), mobile sidebar with close button and `aria-label`.
- Map interactions (`BaseMap.tsx`) are mouse-driven; no keyboard alternative for selecting segments other than the list view in Traffic Explorer. Colour-only congestion encoding on the map (no legend text/pattern check performed).
- No i18n; timestamps rendered with `toLocale*` in the viewer's timezone while backend aggregations are in UTC (see AUDIT-006 note on timezones).
- **Not verified:** contrast ratios, focus order, screen-reader labels on charts, real responsive behaviour — requires running the app.

### 5.4 Frontend performance
- Polling: heatmap 15 s, alerts 15 s, route traffic 15 s, summary 30 s, notifications 30 s, PENDING predictions 5 s. Reasonable for a demo; with AUDIT-014 each poll triggers full-table window queries. `refetchOnWindowFocus: false`, `retry: 1` are sensible.
- MapLibre is excluded from dep optimisation and lazy routes reduce initial bundle; bundle size not measured (build not run).
- Markers are removed on unmount (`BaseMap.tsx:72-75`) — no obvious leak.

### 5.5 Recommended frontend improvements (after P0/P1)
API base URL + non-JSON guard; role-gated hooks; server-side alert filtering and pagination; Profile page; generated API types from OpenAPI; SSE/WebSocket for live tiles once backend supports it; add frontend jobs to CI.

---

## 6. Backend Findings

### 6.1 Architecture
- Clean router → service → repository layering with per-request DI factories in `app/dependencies/`. Domain exceptions mapped centrally in `core/exceptions.py` (27 KB; large but systematic).
- Transactions: `get_db` commits at request end and rolls back on exception; repositories only `flush()`. Correct, but the ingestion loop and seed script manage their own sessions and bypass services (duplicated logic, AUDIT-010).
- Configuration via `pydantic-settings`; `.env` loaded relative to CWD (works for `uvicorn` from `backend/`, fragile otherwise).
- Logging: structured request logs with request id; health endpoints excluded. No JSON log format, no metrics.
- Unused imports flagged by static scan (non-exhaustive): `main.py` (`UTC`, `get_openapi`), `services/incident_service.py` (`AlertType`, `uuid`), `services/notification_service.py` (`uuid`), `services/user_service.py` (`UserNotFoundError`), `services/segment_service.py` (`AppBaseException`), `services/traffic_provider.py` (`Optional`), `models/notification.py` (`relationship`).

### 6.2 Endpoint inventory (59 endpoints, all registered via `routers/__init__.py`)
| Method | Route | Auth (effective) | Implementation status / notes |
|---|---|---|---|
| POST | /auth/register | None | Works; always PUBLIC_USER (AUDIT-002); no rate limit |
| POST | /auth/login | None | Works; timing enumeration (AUDIT-016); no rate limit |
| POST | /auth/logout | None | No-op acknowledgement (stateless JWT) |
| GET/PUT | /users/me | Authenticated | Works; password change w/o current password |
| GET | /health, /health/live, /health/ready | None | Works; `ready` ignores model status (AUDIT-030) |
| GET | /cameras, /cameras/{id} | Authenticated | Works; paginated (`le=500`) |
| POST/PUT/DELETE | /cameras… | ADMIN | Works; delete check swallows errors (AUDIT-023) |
| GET | /segments, /segments/{id}, /segments/{id}/latest-reading | Authenticated | Works |
| POST/PUT/DELETE | /segments… | ADMIN | Works (soft delete) |
| POST | /readings | TC, ADMIN | Works; triggers `AlertEvaluatorService`; unused by UI |
| GET | /readings, /readings/{id} | All roles | Works; unused by UI |
| GET | /alerts, /alerts/{id} | Authenticated | Works; supports `status`/`severity`/`type` filters |
| POST/PUT/PATCH resolve/dismiss | /alerts… | TC, ADMIN | Works |
| DELETE | /alerts/{id} | ADMIN | Works (soft delete) |
| POST | /incidents | TC, ADMIN | Works; updates suppress notifications (AUDIT-011) |
| GET | /notifications/me | Authenticated | Works; unbounded `limit` |
| PATCH | /notifications/{id}/read | Authenticated + owner check | Works (IDOR correctly prevented) |
| GET | /predictions/, /predictions/{id}, /predictions/segment/{id}/upcoming | Authenticated | Works |
| POST | /predictions/segment/{id}/forecast | TC, ADMIN | Works mechanically; outputs not meaningful (AUDIT-005/6/7/8) |
| POST/PATCH/DELETE | /predictions/ manual lifecycle | TC/ADMIN | Works; legacy, unused by UI |
| GET | /routes, /routes/{id}, /{id}/traffic, /{id}/estimate, /compare | Authenticated | Works; compare unbounded (AUDIT-022); stale readings not detected |
| POST/PUT/DELETE + segment add/remove | /routes… | ADMIN | Works; no distance/contiguity integrity (AUDIT-024) |
| GET | /analytics/summary, /congestion-heatmap, /peak-hours, /segments/{id}/history | **None** | **AUDIT-004** |
| GET | /analytics/segments/{id}/trends, /predictions, /reports, /ai-report | TC, ADMIN | Works; ai-report N+1 (AUDIT-022); insight bugs (AUDIT-012) |
| GET | /insights/segment/{id} | TC, ADMIN | Works; rule bugs (AUDIT-012) |

**API design observations:** list endpoints return bare arrays without totals (no pagination metadata); mixed trailing-slash conventions (`/predictions/` vs `/alerts`); `PUT` used for partial updates; versioning via `/api/v1` prefix only. Request validation is generally good (Pydantic, enum query params, `ge`/`le` on most limits).

### 6.3 Authentication and authorization
- **RBAC enforcement is correct where declared**: every write endpoint has `require_role`; reviewed all 59 endpoints (table above). Notification read has an ownership check (no IDOR). Inactive users are rejected per request (`dependencies/auth.py`).
- **Gaps:** AUDIT-002 (provisioning), AUDIT-004 (unauthenticated analytics), AUDIT-015/016 (secrets, rate limiting, password change, revocation, storage). JWT carries `role` and `email` claims but authorization re-reads the user from the DB, so role changes take effect immediately — good.
- **Privilege escalation:** none found. `UserUpdate` does not accept `role`; `RegisterRequest` cannot set role.

### 6.4 Reliability and performance
- Simulation loop: cancels cleanly on shutdown; catches all errors and continues (good), but the `SimulatedTrafficProvider` caches segment state at first tick, so segments created/deleted later are never simulated / keep being simulated until restart (`traffic_provider.py:_initialize_state`).
- Blocking work in async routes: ML inference (AUDIT-022).
- External calls: OSRM adapter has timeouts and error mapping, but is unused.
- No retries/backoff around DB in ingestion; pool size 10 + 20 overflow per worker.
- Readings history, peak hours, AI report: heavy queries (AUDIT-004, 014, 022).

---

## 7. AI/ML Findings

### 7.1 What actually exists
| Capability | Status |
|---|---|
| Vehicle detection / classification / tracking / video ingestion | **Missing entirely** (not in scope of the reference spec) |
| Speed forecasting 15/30/60 min | Implemented — RandomForestRegressor ×3 (PeMS08) |
| Volume forecasting 15/30/60 min | Implemented — RandomForestRegressor ×3 (PeMS08) |
| Congestion classification 15 min | Implemented — HistGradientBoostingClassifier (PeMS08, 4 classes) |
| Pune (India) forecasting experiments | Implemented offline only (`ml/training/pune_runner.py`, reports); **not packaged or served** |
| "AI insights" / "AI report" | Deterministic rule engine (`insight_service.py`), no learned component |
| Anomaly/incident detection | Rule-based thresholds in ingestion/evaluator |

Classification per the requested scale: **"Using pretrained models without meaningful integration"** — the models load and run, but the served inputs violate the training assumptions (AUDIT-005/006/007).

### 7.2 Pipeline architecture (offline)
`ml/data/download_*.py` → `ml/data/adapters/` (PeMS, Pune) → `ml/preprocessing/` (cleaning, temporal alignment) → `ml/features/builder.py` (44 causal features) → `ml/training/split.py` (chronological 70/15/15) → `ml/training/runner.py` (baselines, RF, HGB) → `ml/evaluation/metrics.py` (MAE, RMSE, R², WAPE, regime metrics, confusion matrix, per-class P/R/F1) → `ml/artifacts/packager.py` (joblib, compress=3, model cards with sklearn/numpy versions).

Strengths: explicit leakage tests (`test_feature_leakage.py`, `test_pune_leakage.py`), feature-parity test between offline and runtime builders (`backend/tests/test_ml/test_feature_parity.py`), regime-level error analysis showing the honest weakness on rare congestion (standstill WAPE 122.75 %, `ml/reports/error_analysis.md`).

### 7.3 Evaluation evidence (reported, not re-computed)
From model cards (PeMS08 test split): speed MAE 1.92 / 2.42 / 2.91 km/h (R² 0.866 / 0.765 / 0.650); volume R² 0.973 / 0.966 / 0.956; congestion classifier macro-F1 67.05 %, standstill recall 60.54 %, heavy recall 71.81 %. Inference latency reported ~1–3 ms per 1k rows. **These metrics describe PeMS08 freeways only and say nothing about the served Pune corridor.** No online evaluation exists (predictions are never joined back to the actual readings at `prediction_for`), although the schema makes this possible.

### 7.4 Serving / integration issues
AUDIT-005 (cadence), AUDIT-006 (domain, timezone, segment id, occupancy), AUDIT-007 (congestion taxonomy), AUDIT-008 (confidence), AUDIT-030 (registry failure modes), AUDIT-022 (sync inference). Additional:
- Models are baked into the Docker image; `model_version` strings (`rf-speed-h15-v1`) are hard-coded in the engine rather than read from model cards.
- `requirements.txt` pins sklearn 1.5.2 matching the cards — good; but nothing checks the runtime version against the card at load time (the audit sandbox's sklearn 1.9.1 could not unpickle the artifact).
- Predictions are only created on demand; the live simulation never triggers forecasts, so "Prediction Center" data goes stale unless an operator clicks Forecast.

### 7.5 AI improvement roadmap (ordered, practical for the current stack)
| # | Current state | Gap | Why it matters | Approach | Benefit | Complexity |
|---|---|---|---|---|---|---|
| 1 | 12 latest rows used as 60-min window | No resampling / gap handling | Features meaningless at 15 s cadence | SQL `date_bin` to 5-min buckets; freshness check | Valid inputs | S |
| 2 | UTC calendar features | Wrong local hour/rush flags | Rush-hour signal misaligned by 5.5 h | Store segment timezone; convert before features | Correct seasonality | S |
| 3 | PeMS08 models on Pune data | Domain mismatch | Predictions untrustworthy | Retrain on in-domain data (simulated history with the same generator, or Pune dataset with unit fixes) using existing pipeline | Meaningful forecasts | M |
| 4 | Three congestion definitions | Inconsistency | Contradictory UI | Single ratio-based taxonomy everywhere; retrain classifier with 5 classes | Coherent alerts/forecasts | M |
| 5 | Constant confidence | Misleading | Users over-trust | `predict_proba`, tree spread or quantile regression | Honest uncertainty | M |
| 6 | No online evaluation | Unknown live accuracy | Cannot detect drift | Nightly job: join predictions to actual readings, store MAE by horizon/segment; surface in Prediction Analytics | Monitoring | M |
| 7 | On-demand forecasts only | Stale predictions | Dashboard shows old/none | Scheduled batch forecasts every 5 min for all segments (single worker) | Fresh forecasts | S–M |
| 8 | Model selection by hard-coded names | No versioning workflow | Risky updates | Registry reads card manifest; version + sklearn check; expose in `/health/ready` | Safe rollouts | S |

Deep learning (LSTM/GNN) is **not** recommended until items 1–6 are done; the current bottleneck is data alignment, not model capacity.

---

## 8. Database Findings

### 8.1 Current schema (from models + migrations)
`users`, `traffic_cameras`, `traffic_segments` (FK camera SET NULL), `traffic_readings` (BIGINT PK, FK segment RESTRICT), `routes`, `route_segments` (FK route CASCADE, FK segment RESTRICT, unique `(route_id, sequence_order)`), `alerts` (FK segment RESTRICT, FK created_by SET NULL), `traffic_predictions` (FK segment RESTRICT), `notifications` (FKs CASCADE, unique `(recipient_user_id, alert_id)`). Native PG enums for statuses/levels; `users.role` is `VARCHAR` + check constraint. Soft delete (`deleted_at`) on all mutable entities. UUID PKs (DB default `gen_random_uuid()` on users only; app-side `uuid4` elsewhere).

### 8.2 Model ↔ migration consistency
- Column sets match for all 8 tables (scripted comparison).
- Chain is linear: `0001 → … → 0008 → 3b8c7d3f099c → 0009` (mixed naming convention; no branches). A fresh database **should** migrate successfully (not executed).
- Index definitions differ cosmetically: model declares `ix_traffic_readings_recorded_at` ascending, migration creates it `DESC` — `alembic revision --autogenerate` may emit spurious diffs.
- Downgrade defect: AUDIT-013.

### 8.3 Missing constraints / indexes
- Partial unique index for one ACTIVE alert per `(segment_id, alert_type)` (AUDIT-025).
- Unique `(segment_id, recorded_at)` on readings, or idempotency key (AUDIT-025).
- Unique `(route_id, segment_id)` on `route_segments` (AUDIT-024).
- Check `prediction_for > requested_at`; `horizon_minutes IN (15,30,60)` if horizons are fixed.
- Index for `traffic_predictions(segment_id, status, prediction_for)` matching `get_upcoming_for_segment` (existing `(segment_id, prediction_for)` is close).

### 8.4 Query efficiency and scalability
AUDIT-014 (window functions over full table on hot paths; no retention), AUDIT-004 (Python-side bucketing of up to 1M rows), AUDIT-022 (N+1 in AI report). No N+1 in route traffic/estimate (batched — verified). Connection pool 10+20 per worker; with 2 workers that is up to 60 connections — check managed-Postgres limits.

### 8.5 Integrity and security
Parameterised queries throughout (SQLAlchemy Core/ORM; the one `text()` query binds parameters) — no SQL injection found. Passwords bcrypt-hashed (12 rounds). Credentials only via env. No audit trail beyond `created_by` on alerts; status changes (resolve/dismiss) do not record who performed them.

### 8.6 Traffic-specific modelling
Adequate for the current scope (segments, readings, routes, alerts, predictions). Gaps worth adding only if needed: segment/corridor timezone; prediction outcome (actual vs predicted) for evaluation; roll-up tables for historical analytics; alert lifecycle audit (who resolved/dismissed, when). A `vehicle_detections` or camera-stream table is **not** needed unless computer vision is added to scope.

---

## 9. Security Findings

### 9.1 Confirmed vulnerabilities (exploitable)
| ID | Issue | Impact |
|---|---|---|
| AUDIT-004 | Unauthenticated analytics endpoints with unbounded queries | Data exposure; DoS by unauthenticated users |
| AUDIT-016 | Password change without current password | Stolen token → permanent takeover |
| AUDIT-015 | No rate limiting on login/register | Credential stuffing; mass account creation |
| AUDIT-022 | Unbounded `route_ids` / `limit` on authenticated endpoints (any self-registered user) | Resource exhaustion |

### 9.2 Security weaknesses
Placeholder JWT secret accepted; docs always public; SQL echo in debug; python-jose advisories; token in localStorage; no revocation; login timing enumeration; unvalidated `X-Request-ID`; `allow_credentials=True` (AUDIT-015, 016, 029).

### 9.3 Hardening recommendations
Security headers (CSP, HSTS) on the frontend host; request-size limits at the proxy; structured audit logging for admin actions; `pip-audit`/`npm audit` in CI; Dockerfile already runs as non-root (good) — also pin base image digest.

**Secrets check:** `backend/.env` and `frontend/.env` are git-ignored and not tracked (verified against `.git/index`). The backend `.env` uses a placeholder JWT secret and default local database credentials (values redacted). CI workflow contains throwaway test credentials only.

---

## 10. Integration Findings

| # | Workflow | Implemented? | Status | Breaks at |
|---|---|---|---|---|
| 1 | Login → JWT → role → dashboard | Yes | **Works locally; broken in documented prod deploy**; operator roles unobtainable | AUDIT-001, AUDIT-002 |
| 2 | Camera/video → ingestion → preprocessing → inference | **No** (no CV) | Not applicable | — |
| 3 | Simulated reading → persistence → alert → notification | Partially | Readings persist; alerts/notifications fail FK on fresh DB; duplicate loops with 2 workers | AUDIT-003, 009, 010 |
| 4 | Readings → analytics → API → dashboard | Yes | Works; unauthenticated and does not scale | AUDIT-004, 014 |
| 5 | Forecast request → feature build → model → DB → Prediction Center | Yes | Mechanically works; semantic skew | AUDIT-005–008 |
| 6 | Congestion → alert → controller notification | Partially | Two pipelines; escalations never notified; delivery is log-only | AUDIT-010, 011 |
| 7 | Historical retrieval → charts/reports | Yes | Works for small data; peak-hour labelling suspect | AUDIT-004, §5.2 |
| 8 | Admin CRUD → permission → DB | Yes | Works once an admin exists | AUDIT-002 |
| 9 | Route compare → recommendation | Yes | Works on seeded geometry; maps API unwired; stale readings not flagged | AUDIT-021 |
| 10 | Incident report → alert → notification | Yes | Works; updates not notified | AUDIT-011 |

Request/response contracts: all frontend URLs exist on the backend (scripted check). Schema-level contract drift between `api/models.ts` and Pydantic schemas was not machine-verified.

---

## 11. Testing Findings

### 11.1 Inventory (static count of test functions)
| Suite | Files | Test functions | Runs in CI |
|---|---|---|---|
| Backend (`backend/tests`) | 61 | 378 (+2 parametrised decorators) | Yes (SQLite) |
| ML (`ml/tests`) | 22 | 78 | Yes (after network download) |
| Frontend unit (Vitest) | 13 | 66 | **No** |
| Frontend e2e (Playwright, Edge only) | 1 | 1 | **No**; requires non-existent admin user |

README claims 384 backend / 62 frontend tests; the counts are close but not identical (parametrisation/added tests).

### 11.2 Executed in this audit
| Command | Result |
|---|---|
| `python -m compileall -q app alembic tests scripts` | Pass |
| `pytest ml/tests -q` (sandbox, sklearn 1.9.1, artifacts partially present) | 77 passed, 5 skipped, 14 failed — 13 environmental (missing large artifacts in audit copy / sklearn version mismatch), 1 genuine (AUDIT-027) |
| Backend pytest, frontend vitest/tsc/lint/build, Playwright | **Not executed** (dependencies unavailable; no installs permitted) |

### 11.3 Coverage gaps and quality issues
- PostgreSQL-specific behaviour untested; 5 backend tests skipped for `date_trunc` (AUDIT-017).
- FK enforcement absent in SQLite → AUDIT-003 invisible to tests.
- Tests encode the unauthenticated analytics behaviour (`test_get_summary`) — tests assert current behaviour rather than the documented contract.
- No tests for: multi-worker ingestion, alert escalation notifications, insight rule correctness against real trend ordering, migration downgrade/upgrade round-trip, timezone handling, forecast with 15-second data.
- ML: good leakage/schema/determinism coverage; no test that serving-time inputs match the training distribution.
- Frontend: tests mock API hooks (12 files use `vi.mock`), so integration with the real client/base URL is untested — exactly where AUDIT-001 lives.

---

## 12. DevOps and Deployment Findings

**Current deployment architecture (documented):** frontend static on Vercel; backend Docker on Render; managed PostgreSQL; migrations run in `entrypoint.sh` before Uvicorn.

| Area | Finding |
|---|---|
| Frontend deploy | **Blocker** — AUDIT-001 |
| Identity bootstrap | **Blocker** — AUDIT-002 |
| Backend image | Good: slim base, non-root user, healthcheck on `/health/live`, models baked in. Weak: test deps installed, no pinned base digest, `--workers 2` default (AUDIT-009) |
| Migrations at startup | Works for single instance; with multiple replicas, concurrent `alembic upgrade` can race — run as a release/pre-deploy step instead |
| CI | Backend tests (SQLite), Alembic upgrade on PG, ML tests (network), Docker build. Missing: frontend, lint/type checks (ruff configured in `pyproject.toml` but never run), security scanning, migration round-trip |
| Local dev | No `docker-compose.yml` for Postgres + backend + frontend; setup is manual. README commands partly wrong (`python seed.py`, `uv pip install -r pyproject.toml`) |
| Observability | Request logs only; no metrics, tracing, error reporting, or model/ingestion health |
| Backups/retention | Not addressed; readings grow unbounded (AUDIT-014) |
| Config | `.env.example` (backend) defaults to production values with `<placeholders>` — copying it per README for local dev yields an invalid `DATABASE_URL` |

**Readiness:** Local development — usable with manual steps and a manual SQL role update. Team development — needs compose file, CI for frontend, admin bootstrap. Staging — blocked by AUDIT-001/002/003. Production — not ready (security, scalability, ML validity).

---

## 13. Technical Debt (prioritised)

1. **Duplicated domain logic** in `ingestion_service.py` and `seed_demo.py` (alerts, notifications, congestion thresholds) instead of reusing services — root of AUDIT-003/010.
2. **Three congestion definitions** (simulation density, PeMS absolute speed, speed-limit ratio) — AUDIT-007.
3. **Legacy ML code paths** kept "for backward compatibility": `PredictionEngine.train()`/`predict()` no-ops, `readings_to_feature_matrix`, `build_inference_features`, `model_adapter.py` protocol with `fit()` — unused by the service; misleading docstrings ("trains on 90 days").
4. **Dead integrations:** `OSRMAdapter`, `maps_*` settings, `usePredictions` hook, template assets.
5. **Documentation drift** across README, `docs/`, `backend/docs/`, ML reports (AUDIT-026) — large docs (`ENGINEERING_DESIGN_V2.md` 79 KB, `IMPLEMENTATION_PROGRESS.md` 26 KB) are hard to keep accurate.
6. **SQLite test harness** diverging from production DB (AUDIT-017).
7. **Hand-maintained TS models** mirroring Pydantic schemas.
8. **Broad `except Exception`** in `camera_service.py:227` (AUDIT-023) and silent `pass` blocks in `insight_service.py`.
9. **`core/exceptions.py`** (27 KB) — one handler per exception; could be a table-driven mapping.
10. **Large binaries in git** and stub `uv.lock` (AUDIT-028).

No `TODO`/`FIXME`/`HACK`/`NotImplemented` markers were found in backend `app/` or `scripts/`; incompleteness is instead signalled by placeholders (`/profile`), "Stage 2" stubs (`LogNotificationProvider`) and hard-coded values.

---

## 14. Prioritized Remediation Roadmap

| Phase | Focus | Tasks (issue → complexity) | Priority | Dependencies | Expected Outcome |
|---|---|---|---|---|---|
| Phase 0 | Critical blockers | Frontend API base URL + non-JSON guard (001 → S); admin bootstrap + ADMIN user management endpoints (002 → M); authenticate analytics endpoints and bound history/peak-hour queries (004 → S/M); remove hard-coded admin UUID, use NotificationService (003 → S); production secret/docs guards (015 → S) | P0 | 003 after 002 | Deployable, securable demo with working operator workflows |
| Phase 1 | Core functionality | Single ingestion worker / advisory lock (009 → S); unify alert pipelines + auto-resolve (010 → M); escalation notifications (011 → S); insight fixes (012 → S); active-alert server filtering (018 → S); role-gated frontend hooks (019 → S); Profile page (020 → S); password-change & token revocation (016 → M); rate limiting (015 → S) | P1 | Phase 0 | Correct alerting/notifications; consistent RBAC UX |
| Phase 2 | Integration & reliability | PostgreSQL-backed tests, un-skip date_trunc tests, frontend CI job, Playwright in CI with seeded users (017 → M); migration round-trip fix + CI check (013 → S); partial unique indexes + IntegrityError handling (025 → S); model registry fail-fast + readiness (030 → S); fix camera delete except (023 → S); ML test isolation (027 → S); docker-compose for local dev (S) | P1/P2 | Phase 0 | Tests catch real defects; safer concurrency |
| Phase 3 | AI & performance | Resampling + freshness (005 → S); timezone-aware features (006 → S); unified congestion taxonomy (007 → M); in-domain retraining (006 → M); real confidence (008 → M); scheduled batch forecasts + online evaluation (§7.5 → M); DISTINCT ON / current-state table, retention, roll-ups (014 → M/L); offload inference, cap compare, batch insights (022 → S/M) | P2 | Phases 0–2 | Meaningful forecasts; dashboard queries O(segments) not O(history) |
| Phase 4 | UI/UX & refinement | Maps/OSRM decision (021 → M); route integrity (024 → S); OpenAPI-generated TS types (S); accessibility pass on map/charts (M); peak-hours labelling (S); pagination metadata (S) | P2/P3 | Phase 1 | Polished, consistent UX |
| Phase 5 | Production hardening | Observability (metrics, error tracking, model/ingestion health) (M); migrate python-jose → PyJWT (S); dependency split + lock + `pip-audit`/`npm audit` (028 → S); Git LFS for models (S); migrations as release step (S); request-id validation (029 → S); backups/retention policy (M); docs consolidation (026 → M) | P2/P3 | Phase 2 | Operable, auditable service |

---

## 15. Final Project Scorecard

| Category | Score | Reason |
|---|---:|---|
| Architecture | 6/10 | Clean layering and DI; but domain logic duplicated in ingestion/seed, in-process background loop tied to web workers, dead integration code |
| Frontend/UI | 6/10 | Complete page coverage, sensible state management and role-aware nav; production API wiring broken, placeholder profile, error tiles for public users, untested in CI (build not verified) |
| Backend | 6/10 | 59 coherent endpoints, centralised errors, health checks; insight/alert/notification logic bugs, hard-coded UUID, no user administration |
| API Design | 6/10 | Consistent REST naming, validation, versioned prefix; no pagination metadata, unbounded parameters, mixed slash conventions, auth contract drift from docs |
| AI/ML Implementation | 4/10 | Strong offline methodology and documentation; served predictions are out-of-domain, mis-sampled, timezone-shifted, with inconsistent congestion semantics and constant confidence; no CV despite the name |
| Database | 6/10 | Model/migration parity, FKs, checks, useful indexes; no retention/partitioning, missing uniqueness for alerts/readings, broken notifications downgrade |
| Security | 4/10 | Good basics (bcrypt, RBAC on writes, generic errors, non-root container); unauthenticated heavy endpoints, no rate limiting, weak-secret acceptance, password change without re-auth, no admin provisioning |
| Testing | 5/10 | Large and well-organised suites with ML leakage tests; SQLite harness hides PG defects, skipped analytics tests, frontend/e2e not in CI, tests codify an auth gap; backend/frontend suites not executed in this audit |
| Performance | 4/10 | Batched route queries are good; full-table window functions on 15-s polling paths, million-row Python bucketing, N+1 AI report, sync inference in async handlers |
| Deployment Readiness | 3/10 | Dockerfile and CI exist; documented deploy cannot work (frontend), no admin bootstrap, unsafe worker default, no monitoring |
| Maintainability | 6/10 | Readable code, docstrings, consistent patterns; documentation drift, legacy ML shims, hand-mirrored types, large binaries in git |

### Five things that must be fixed first
1. Implement `VITE_API_BASE_URL` (or an API rewrite) so the deployed frontend reaches the backend (AUDIT-001).
2. Provide an admin bootstrap and ADMIN user/role management (AUDIT-002).
3. Require authentication on all analytics endpoints and bound their queries (AUDIT-004).
4. Remove the hard-coded admin UUID; route all alerts through one evaluator/notification path (AUDIT-003, 010).
5. Guarantee a single ingestion loop and reject placeholder secrets / public docs in production (AUDIT-009, 015).

### Five improvements with the greatest technical value
1. Run backend tests against PostgreSQL and add frontend + e2e jobs to CI (AUDIT-017).
2. Resample to 5-minute buckets with local-time features before inference (AUDIT-005/006).
3. One congestion taxonomy end-to-end and in-domain retraining with real confidence (AUDIT-006/007/008).
4. Current-state table or `DISTINCT ON` queries plus retention/roll-ups for readings (AUDIT-014).
5. Online prediction evaluation (predicted vs actual) surfaced in Prediction Analytics (§7.5 #6).

### What currently prevents production readiness
A broken frontend↔backend wiring in the documented deployment; no way to provision privileged users; unauthenticated, unbounded analytics endpoints; alerting that fails on a clean database and duplicates under the default worker count; ML outputs that are not valid for the data they are applied to; a test harness that cannot detect PostgreSQL-level defects; and no observability, retention or rate limiting.

### Recommended order for future development
1. Phase 0 blockers (deploy wiring, identity bootstrap, analytics auth, alert UUID).
2. Make tests trustworthy (PostgreSQL in tests, frontend CI) so subsequent fixes are verified.
3. Fix alerting/notification/insight correctness and concurrency.
4. Fix ML data alignment, then retrain in-domain and add online evaluation.
5. Address database growth and hot-path query performance.
6. UX completion (profile, pagination, accessibility) and maps integration decision.
7. Production hardening (observability, dependency hygiene, backups, docs consolidation).

---

### Issue count by priority (confirmed + suspected findings in §4)
| Priority | Count | IDs |
|---|---:|---|
| P0 — Critical | 4 | 001, 002, 003, 004 |
| P1 — High | 9 | 005, 006, 007, 009, 014, 015, 017, 021*, 030* |
| P2 — Medium | 11 | 008, 010, 011, 012, 013, 016, 018, 022, 023, 025, 026 |
| P3 — Low | 6 | 019, 020, 024, 027, 028, 029 |

\*AUDIT-021 (spec-required maps integration absent) and AUDIT-030 (silent model-load failure) are rated P1 because they affect stated scope and production failure modes respectively, although their code severity is Medium.

*End of report.*



---

## Appendix R. Remediation Status (added 2026-11-30, updated 2026-12-01 after Phase 0, Phase 1 and Phase 2)

The findings above are preserved unchanged as the historical audit record. This appendix maps every original issue to its current state in the working tree. Nothing has been committed or deployed.

Status key:
- **Resolved — verified:** fixed and covered by passing automated tests.
- **Resolved — verified with environment limits:** fixed, but part of the evidence (PostgreSQL execution, browser/component tests) could not run here; see `PHASE_1_REMEDIATION_REPORT.md` §8.
- **Partially resolved:** some aspects fixed and others still open.
- **Open:** not yet addressed.

| ID | Title (abridged) | Status | Where / evidence |
|---|---|---|---|
| AUDIT-001 | Frontend cannot reach backend in production | Resolved — verified (Phase 0) | `PHASE_0_REMEDIATION_REPORT.md` |
| AUDIT-002 | No way to create ADMIN / TRAFFIC_CONTROLLER | Resolved — verified (Phase 0) | `PHASE_0_REMEDIATION_REPORT.md` |
| AUDIT-003 | Hard-coded admin UUID in alerting / seeding | Resolved — verified (Phase 0) | `PHASE_0_REMEDIATION_REPORT.md` |
| AUDIT-004 | Unauthenticated / unbounded analytics | Resolved — verified (Phase 0) | `PHASE_0_REMEDIATION_REPORT.md` |
| AUDIT-005 | Training/serving cadence skew | Resolved — verified (Phase 2) | Readings resampled to 12 × 5-minute steps (nearest-step, jitter-tolerant, ≤2 interpolated gaps), freshness check, 422 with reason; `tests/test_ml/test_production_inference.py` |
| AUDIT-006 | Models out-of-domain for served data | Partially resolved (Phase 2) | Local-time (IST) calendar features; training domain surfaced in readiness and UI. **Retraining on Pune data blocked** (dataset requires network download; decision on target domain needed) |
| AUDIT-007 | Inconsistent congestion semantics | Resolved — verified (Phase 2) | Speed/limit ratio for forecasts at every horizon, simulator and seed; manual readings keep the operator's level (documented) |
| AUDIT-008 | Constant `confidence_score` | Resolved — verified (Phase 2) | Per-prediction tree agreement; UI labels it "Model agreement" |
| AUDIT-009 | Two simulation loops with `WEB_CONCURRENCY=2` | Resolved — verified with environment limits (Phase 1, Task 1) | DB lease + fencing, dedicated worker; `tests/test_ingestion/test_ingestion_ownership.py` (incl. 2 real OS processes) |
| AUDIT-010 | Two divergent alerting pipelines | Resolved — verified with environment limits (Phase 1, Task 2) | Single `AlertEvaluatorService`; `tests/test_alerts/test_alert_pipeline_parity.py` |
| AUDIT-011 | Escalation / incident-update notifications suppressed | Resolved — verified (Phase 1, Task 3) | Event keys + `uq_notifications_recipient_event`; parity and notification tests |
| AUDIT-012 | Insight engine wrong trend hour / resolved alerts | Resolved — verified (Phase 1, Task 4) | `tests/test_insights/test_insight_trend_and_alerts.py` (fails on original code) |
| AUDIT-013 | Migration downgrade leaves enum behind | Resolved — verified on PostgreSQL 16 (Phase 2) | `DROP TYPE IF EXISTS` in downgrade; up/down/up/down/up executed on a real server |
| AUDIT-014 | Unbounded readings growth / hot-path queries | Resolved (Phase 0 queries + Phase 2 retention) | Latest-state query 0.5 ms on 1.32M rows (PostgreSQL EXPLAIN ANALYZE); `scripts/prune_readings.py` (dry run by default) |
| AUDIT-015 | Insecure defaults and missing production guards | Resolved — verified (Phase 0, Phase 1, Phase 2) | Production guards, DB-backed rate limiting, `python-jose` → PyJWT (tokens compatible both ways) |
| AUDIT-016 | Account-security gaps | Resolved — verified (Phase 1, Task 8) | `tests/test_auth/test_account_security.py` (bcrypt-specific cases also run with real bcrypt). Token storage kept in `localStorage` + CSP (documented decision) |
| AUDIT-017 | Tests run only on SQLite | Resolved (Phase 2), first CI run pending | `TEST_DATABASE_URL`; CI runs migrations up/down/up and the full suite on PostgreSQL 16; PostgreSQL-only tests repaired; local validation through psql against a real server |
| AUDIT-018 | Active alerts filtered client-side from latest 100 | Resolved — verified with environment limits (Phase 1, Task 5) | Server-side filters, `X-Total-Count`, paginated Alerts page; backend tests + frontend logic tests; React component tests not executed here |
| AUDIT-019 | PUBLIC_USER calls operator-only endpoints | Resolved — verified with environment limits (Phase 1, Task 6) | Role-gated `useInsights`; `tsc` passes; React component tests not executed here |
| AUDIT-020 | Profile page placeholder | Resolved — verified with environment limits (Phase 1, Task 7) | `pages/Profile.tsx`; validation logic tests pass; React component tests not executed here |
| AUDIT-021 | Maps / traffic-API integration dead code | Resolved, opt-in (Phase 2) | OSRM wired into travel-time estimates behind `MAPS_ROUTING_ENABLED` (off by default; enabling an external service is the operator's decision) |
| AUDIT-022 | Request amplification | Resolved (Phase 1 + Phase 2) | route_ids ≤ 10, notifications limit ≤ 200, forecast fetch ~75 min, inference in a thread pool, AI report narrow query |
| AUDIT-023 | Camera delete swallows exceptions | Resolved — verified (Phase 2) | ORM count; errors propagate; linked camera → 409 |
| AUDIT-024 | Route integrity | Resolved (Phase 2; contiguity opt-in) | Unique member (migration 0015, non-destructive), derived distance; contiguity via `ROUTE_CONTIGUITY_MAX_GAP_KM` |
| AUDIT-025 | DB-level de-duplication | Resolved — readings unique key added by migration `0016` (non-destructive: skipped with a WARNING if duplicates already exist) | Partial unique index + advisory locks; IntegrityError → 409; `POST /readings` exact duplicate → 409 `DUPLICATE_READING`, serialised per segment. Existing duplicates are never deleted; clean them up and create the index manually if `0016` warns |
| AUDIT-026 | Documentation drift | Resolved (Phase 2) | Discrepancy audit; API reference rewritten + generated `API_ENDPOINTS.md` with drift test; ML docs aligned with model cards (suspicious classifier card and Pune units flagged) |
| AUDIT-027 | ML tests depend on a download | Resolved (Phase 2) | Consistent skip |
| AUDIT-028 | Dependency and artifact management | Partially resolved (Phase 2) | `requirements-dev.txt`, Playwright output ignored, frontend CI. Open: real lockfile (network), Git LFS for ~160 MB models (repository decision) |
| AUDIT-029 | Unvalidated `X-Request-ID` | Resolved — verified (Phase 2) | 8–64 chars `[A-Za-z0-9._-]`, otherwise regenerated |
| AUDIT-030 | Silent partial model registry | Resolved — verified (Phase 2) | Instance published only after full load, back-off, readiness 503 when required, fail fast in production, 503 FORECAST_UNAVAILABLE |

**Phase 3 (2026-12-01):**
- per-recipient notification isolation (closes the Phase 1/2 deferral);
- readiness reports ingestion lease status (informational);
- accessibility: label associations, modal dialog semantics, focus and Escape.

Evidence is in `PHASE_2_REMEDIATION_REPORT.md` §8.
