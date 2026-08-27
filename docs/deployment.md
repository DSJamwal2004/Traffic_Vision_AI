# Traffic Vision AI Deployment Guide

## 1. Architecture
Traffic Vision AI utilizes a modern, decoupled architecture:
- **Frontend**: React SPA built with Vite. Deployed as a static site (e.g., on Vercel).
- **Backend**: FastAPI web service handling API requests and background traffic ingestion. Deployed as a Dockerized web service (e.g., on Render).
- **Database**: PostgreSQL (managed).
- **Map Provider**: MapLibre GL JS fetching vector tiles (e.g., from CartoDB or Protomaps).

## 2. Prerequisites
- A managed PostgreSQL instance (e.g., Render Managed PostgreSQL or Neon).
- A platform for Dockerized backend deployment (e.g., Render).
- A platform for static frontend deployment (e.g., Vercel).

## 3. Render Backend Setup
1. Create a new Web Service on Render and connect the repository.
2. Ensure the environment is set to Docker (using `backend/Dockerfile`).
3. Set the following environment variables (see section 6).

## 4. Render PostgreSQL Setup
1. Provision a PostgreSQL instance.
2. Copy the Internal or External Database URL (ensure it starts with `postgresql+asyncpg://` when setting the backend environment variable).

## 5. Vercel Frontend Setup
1. Create a new Project on Vercel and connect the repository.
2. Set the Root Directory to `frontend`.
3. Set the Framework Preset to Vite.
4. Add the necessary environment variables (see section 6).
5. Deploy. The repository contains a `vercel.json` to handle SPA routing fallback automatically.

## 6. Environment Variables

### Backend
| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `DATABASE_URL` | `<managed-postgres-url>` |
| `JWT_SECRET_KEY` | `<secure-random-secret>` |
| `ALLOWED_ORIGINS` | `<frontend-url>` (e.g., `https://my-traffic-app.vercel.app`) |

### Frontend
| Variable | Value |
|---|---|
| `VITE_API_BASE_URL` | `<backend-url>` (e.g., `https://my-backend.onrender.com`) |
| `VITE_MAP_STYLE_URL` | `<map-style-url>` |

## 7. Migrations
The backend Docker image automatically runs Alembic migrations on startup via `entrypoint.sh` before starting Uvicorn. No manual migration step is required.

## 8. Demo Seeding
To populate the database with the synthetic 7-day historical dataset and demo infrastructure:
1. Ensure the database has been migrated.
2. Connect to your database locally and run the seed script with the `DATABASE_URL` exported:
```bash
cd backend
export DATABASE_URL="<managed-postgres-url>"
python scripts/seed_demo.py
```

## 9. Simulation Configuration
### Normal Production (No Simulation)
```env
TRAFFIC_INGESTION_ENABLED=false
```

### Demo / Portfolio (Live Simulation)
To enable the background simulation loop that generates real-time telemetry:
```env
TRAFFIC_INGESTION_ENABLED=true
TRAFFIC_PROVIDER=simulation
TRAFFIC_SIMULATION_INTERVAL_SECONDS=15
```

## 10. CORS
The backend utilizes strict CORS. `ALLOWED_ORIGINS` must exactly match the frontend deployment URL. Wildcards (`*`) are not supported because `allow_credentials=True` is required for JWT.

## 11. SPA Routing
The frontend SPA requires routing fallbacks to `index.html`. A `vercel.json` is included in the `frontend` directory to handle this automatically for Vercel deployments.

## 12. Health Checks
The backend provides a liveness endpoint suitable for Render or Kubernetes health checks:
- Path: `/api/v1/health/live`
- Method: GET
- Expected HTTP Code: 200

## 13. ML Artifacts
The pre-trained Machine Learning artifacts (pkl files and metadata) are baked directly into the Docker image under `/app/ml/artifacts/`. No external storage is required.

## 14. Single-Instance Ingestion Constraint
> **WARNING**: If `TRAFFIC_INGESTION_ENABLED=true`, the backend **must** be deployed with a single process/worker (`WEB_CONCURRENCY=1`). Scaling to multiple replicas or workers will result in multiple ingestion loops generating duplicate traffic data concurrently.

## 15. Production vs Demo Settings
Ensure that `TRAFFIC_INGESTION_ENABLED=false` for any real-world production deployment. The live simulation is intended strictly for portfolio or demo environments.

## 16. Post-Deployment Smoke Test
1. Access the Vercel frontend URL.
2. Register a new account and login.
3. Verify the Map loads correctly on the Dashboard.
4. Navigate to Traffic Explorer and select a segment to confirm API data retrieval.
5. If the simulation is enabled, wait 30 seconds to observe real-time telemetry updates.
