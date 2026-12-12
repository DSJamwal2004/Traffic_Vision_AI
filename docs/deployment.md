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
4. Add the environment variables from section 6 (Project → Settings → Environment Variables), **including `VITE_API_BASE_URL`**, for the Production (and Preview, if used) environments.
5. Deploy. The repository contains a `vercel.json` that serves `index.html` for client-side routes **except `/api/...`**.

**How the API URL reaches the browser:** Vite inlines `VITE_*` variables into the JavaScript bundle at build time. Vercel must therefore have `VITE_API_BASE_URL` set *before* the build runs; changing it later requires a redeploy. The value is public — never put secrets in `VITE_*` variables.

`VITE_API_BASE_URL` is the backend **origin** without `/api/v1` and without a trailing slash, e.g. `https://<your-backend-host>`. All requests are built centrally in `frontend/src/api/client.ts` as `${VITE_API_BASE_URL}/api/v1/...`. Leave it empty only for local development (the Vite dev server proxies `/api` to `http://localhost:8000`) or when a reverse proxy serves the API under the same origin as the SPA.

## 6. Environment Variables

### Backend
| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `DATABASE_URL` | `<managed-postgres-url>` |
| `JWT_SECRET_KEY` | `<secure-random-secret>` |
| `ALLOWED_ORIGINS` | `<frontend-url>` (e.g., `https://my-traffic-app.vercel.app`) — exact origin(s), comma-separated; `*` is rejected in production |
| `API_DOCS_ENABLED` | Optional. Unset = `/docs`, `/redoc`, `/api/v1/openapi.json` disabled in production |
| `WEB_CONCURRENCY` | Any value; ingestion ownership is guarded by a database lease (see section 15) |
| `TRAFFIC_INGESTION_EMBEDDED` | `true` (default): a web worker may own ingestion. `false`: run the dedicated worker instead (section 15) |
| `TRAFFIC_INGESTION_LEASE_TTL_SECONDS` | Optional. Default `max(60, 4 × TRAFFIC_SIMULATION_INTERVAL_SECONDS)`; must exceed the interval |
| `ALERT_EVALUATION_MAX_READING_AGE_MINUTES` | Default `60`. Older manually submitted readings are stored but do not change live alerts |
| `RATE_LIMIT_TRUSTED_PROXY_HOPS` | **Set `1` behind one load balancer (Render, Heroku, ECS ALB).** `0` (default) uses the TCP peer address (see section 18) |
| `RATE_LIMIT_ENABLED` | Default `true`. Other `RATE_LIMIT_*` limits/windows are listed in section 18 |
| `ML_MODELS_REQUIRED` | Unset = `true` in production: startup fails and `/health/ready` returns 503 if the model artifacts cannot be loaded (section 20) |
| `FORECAST_MAX_READING_AGE_MINUTES` | Default `15`. Forecasts need a reading this recent and data in each of the last twelve 5-minute intervals |
| `TRAFFIC_LOCAL_UTC_OFFSET_MINUTES` | Default `330` (IST). Local clock used for forecast calendar features and demo seed profiles |
| `MAPS_ROUTING_ENABLED` | Default `false`. Opt-in maps-provider travel times (section 21) |
| `ROUTE_CONTIGUITY_MAX_GAP_KM` | Unset = off. When set, route segments must connect within this distance (section 21) |
| `READINGS_RETENTION_DAYS` | Default `90`, used by `scripts/prune_readings.py` (section 22) |

### Frontend
| Variable | Value |
|---|---|
| `VITE_API_BASE_URL` | **Required.** Backend origin, e.g. `https://<your-backend-host>` (no `/api/v1`, no trailing slash). Build-time variable. |
| `VITE_MAP_STYLE_URL` | `<map-style-url>` |

### Production configuration guards
With `APP_ENV=production` the backend **refuses to start** if `JWT_SECRET_KEY` is a placeholder/example value, shorter than 32 characters, repetitive or low-entropy, or if `ALLOWED_ORIGINS` contains `*`. The error explains what to fix without printing the secret. Generate a secret with:
```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```
In production the interactive API docs are disabled by default and SQL statement logging is forced off even if `DEBUG=true`.

## 7. Migrations
Phase 1 adds migrations `0010`–`0014`, Phase 2 adds `0015`, and Phase 3 adds `0016` (a unique key on `(segment_id, recorded_at)` for readings; like `0015` it keeps all data, skips the index and logs a WARNING if duplicate readings already exist, and takes a brief write lock on `traffic_readings` while building the index; with a very large table create it manually with `CREATE UNIQUE INDEX CONCURRENTLY`). `0015` (ingestion lease table, notification event keys, one active system congestion alert per segment, `users.token_version`, rate-limit counters, and — `0015` — a unique segment per route; if a route already contains a segment twice, `0015` keeps the data, skips the constraint and logs a WARNING explaining how to add it after cleanup). They run automatically through `entrypoint.sh` (`alembic upgrade head`). Back up the database first; `0012` resolves pre-existing duplicate *active system-generated congestion* alerts (keeping the newest per segment) before creating its unique index, and briefly locks the `alerts` table while doing so.

The backend Docker image automatically runs Alembic migrations on startup via `entrypoint.sh` before starting Uvicorn. No manual migration step is required.

## 8. Initial Administrator (required once per database)
Self-registration only ever creates `PUBLIC_USER` accounts. Administrative and traffic-controller features stay inaccessible until the first ADMIN exists. After the first successful deploy (migrations applied):

1. Open a shell in the running backend service (Render: *Shell* tab), or run locally with the production `DATABASE_URL` and `JWT_SECRET_KEY` exported.
2. Run the bootstrap. The password is read without echo, or from standard input — never as an argument:
   ```bash
   cd /app            # inside the container; use backend/ locally
   python scripts/create_admin.py --email <admin-email> --full-name "<name>"
   # or, non-interactively:
   printf '%s\n' "$ADMIN_PASSWORD" | python scripts/create_admin.py --email <admin-email> --password-stdin
   ```
3. Log in as that user and grant other roles via the ADMIN API, e.g.:
   ```bash
   curl -X PATCH "https://<your-backend-host>/api/v1/users/<user-id>/role" \
        -H "Authorization: Bearer <admin-token>" -H "Content-Type: application/json" \
        -d '{"role": "TRAFFIC_CONTROLLER"}'
   ```
   (`GET /api/v1/users` lists user ids.)

The script is idempotent: re-running it for the same admin changes nothing, and it refuses to create another admin once an active ADMIN exists. See `backend/docs/AUTHENTICATION.md` for all cases.

## 9. Demo Seeding
To populate the database with the synthetic 7-day historical dataset and demo infrastructure:
1. Ensure the database has been migrated (and, if you want seeded alerts to produce notifications, that the initial administrator from section 8 exists).
2. Connect to your database locally and run the seed script with the `DATABASE_URL` exported:
```bash
cd backend
export DATABASE_URL="<managed-postgres-url>"
python scripts/seed_demo.py
```
The seed commits predictions, alerts and notifications in separate transactions. Notifications are sent to the existing active ADMIN / TRAFFIC_CONTROLLER users; if there are none, the seed still succeeds and reports that notifications were skipped.

## 10. Simulation Configuration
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

## 11. CORS
The backend utilizes strict CORS. `ALLOWED_ORIGINS` must exactly match the frontend deployment origin (scheme + host, no path or trailing slash). Wildcards (`*`) are rejected at startup in production. Credentialed CORS is disabled (`allow_credentials=False`) because the JWT is sent in the `Authorization: Bearer` header, not in cookies.

## 12. SPA Routing
The frontend SPA requires routing fallbacks to `index.html`. A `vercel.json` is included in the `frontend` directory to handle this automatically for Vercel deployments. The fallback deliberately excludes `/api/...`: if a build is missing `VITE_API_BASE_URL`, API calls fail with a visible 404 (and the client reports a non-JSON response) instead of silently receiving `index.html`.

## 13. Health Checks
The backend provides a liveness endpoint suitable for Render or Kubernetes health checks:
- Path: `/api/v1/health/live`
- Method: GET
- Expected HTTP Code: 200

For load-balancer readiness use `/api/v1/health/ready`: it returns 503 when the database is unreachable or when required ML models are not loaded (section 20).

## 14. ML Artifacts
The pre-trained model artifacts (`ml/artifacts/*.joblib`, about 160 MB, tracked in git, plus their `model_card_*.json` files) are copied into the Docker image under `/app/ml/artifacts/`. No external storage is required. Make sure the build context contains them (for example a full clone, not a sparse checkout): with `ML_MODELS_REQUIRED` (default in production) the app will not start without them.

## 15. Ingestion Ownership (AUDIT-009)
Only one process ingests at a time, whatever the number of workers or replicas. Every candidate competes for a lease row in `background_job_leases`; the owner renews it each tick and the database rejects (fences) a tick whose lease was lost meanwhile. If the owner dies, a standby takes over after `TRAFFIC_INGESTION_LEASE_TTL_SECONDS`.

Two supported layouts:
- **Embedded (default, `TRAFFIC_INGESTION_EMBEDDED=true`)**: each web worker runs a lease-guarded runner; exactly one of them ingests. Safe with `WEB_CONCURRENCY>1`.
- **Dedicated worker (recommended for production-like setups)**: set `TRAFFIC_INGESTION_EMBEDDED=false` on the web service and run a separate process/service with the same environment:
  ```bash
  python -m app.workers.ingestion_worker
  ```
  It exits with code 2 if `TRAFFIC_INGESTION_ENABLED=false`, handles SIGTERM/SIGINT, releases its lease on shutdown and retries database failures with capped exponential backoff.

## 16. Production vs Demo Settings
Ensure that `TRAFFIC_INGESTION_ENABLED=false` for any real-world production deployment. The live simulation is intended strictly for portfolio or demo environments.

## 17. Post-Deployment Smoke Test
1. Access the Vercel frontend URL and open DevTools → Network (filter: `api/v1`).
2. Log in. The `POST …/api/v1/auth/login` request must target **your backend origin** (not the Vercel domain) and return `application/json`. A request to the Vercel domain means `VITE_API_BASE_URL` was missing at build time — set it and redeploy. A browser CORS error means `ALLOWED_ORIGINS` does not contain the exact frontend origin.
3. Log in as the bootstrapped ADMIN and confirm the Admin pages load; register a separate account and confirm it is a `PUBLIC_USER` without admin access.
4. Verify the Map loads correctly on the Dashboard.
5. Navigate to Traffic Explorer and select a segment to confirm API data retrieval.
6. Confirm `https://<your-backend-host>/docs` returns 404 in production.
7. If the simulation is enabled, wait 30 seconds to observe real-time telemetry updates.

## 18. Rate Limiting (AUDIT-015)
Login, registration and password changes are rate limited using counters in the shared database, so limits hold across workers and replicas. Exceeding a limit returns `429` with a `Retry-After` header and a generic message (no email, IP or counts). Limits reset at the end of their window, so nobody is locked out permanently.

| Rule | Default | Settings |
|---|---|---|
| Login attempts per client IP | 30 / 5 min | `RATE_LIMIT_LOGIN_IP_LIMIT`, `RATE_LIMIT_LOGIN_IP_WINDOW_SECONDS` |
| Failed logins per (email, client IP) | 10 / 15 min | `RATE_LIMIT_LOGIN_EMAIL_FAILURES`, `RATE_LIMIT_LOGIN_EMAIL_WINDOW_SECONDS` |
| Failed logins per email, all IPs | 50 / 15 min | `RATE_LIMIT_LOGIN_EMAIL_GLOBAL_FAILURES` (same window) |
| Registrations per client IP | 10 / hour | `RATE_LIMIT_REGISTER_IP_LIMIT`, `RATE_LIMIT_REGISTER_IP_WINDOW_SECONDS` |
| Wrong current password per user | 5 / 15 min | `RATE_LIMIT_PASSWORD_CHANGE_FAILURES`, `RATE_LIMIT_PASSWORD_CHANGE_WINDOW_SECONDS` |

Failure budgets are reserved atomically *before* the password is checked and refunded when the login (or password change) succeeds, so a burst of parallel guesses cannot exceed them, and successful logins never use them up. IPv6 clients are grouped by /64 and IPv4-mapped addresses are folded to IPv4, so address rotation does not reset per-IP limits. Every `X-Forwarded-For` header line is considered.

**Client IP behind a proxy:** with `RATE_LIMIT_TRUSTED_PROXY_HOPS=0` the TCP peer is used. Behind a load balancer that peer is the balancer itself, so all users would share one per-IP budget. Set the number of trusted proxies (usually `1`), and never set it higher than the real number of proxies, or clients could spoof `X-Forwarded-For`. The per-email and per-user rules do not depend on IP.

Known trade-offs:
- Fixed windows allow up to twice the limit across a window boundary.
- From a single IP, an attacker only exhausts their own (email, IP) budget; the real user's login from another address keeps working.
- An attacker using many addresses can exhaust the global per-email budget (50 wrong passwords per 15 min) and keep re-exhausting it, delaying that user's logins for as long as the attack continues. That is the price of capping distributed password guessing. Watch for repeated `Rate limit exceeded | rule=login:email-failures` warnings in the logs, and raise the global budget or add edge/WAF rules if it happens.
- Rows are pruned opportunistically.

## 19. Frontend Security Headers
`frontend/vercel.json` sends a Content-Security-Policy (`script-src 'self'`, no inline scripts or `eval`), `X-Frame-Options: DENY`, `nosniff`, a strict referrer policy and a restrictive `Permissions-Policy`. `connect-src`/`img-src` allow `https:` so the configurable API origin and the CARTO map styles/tiles/glyphs load; tighten them to the exact hosts once those are fixed for a deployment. After deploying, open the map and the dashboard and confirm the browser console shows no CSP violations.

## 20. ML Models and Readiness
The forecast models are loaded at startup from `ml/artifacts` (`ML_ARTIFACTS_DIR` overrides the location). In production (`ML_MODELS_REQUIRED` unset or `true`) the backend refuses to start if they cannot be loaded, and `/api/v1/health/ready` reports `"models": {"loaded": false}` with HTTP 503 instead of serving forecasts that would fail. The readiness body lists the loaded artifacts, the training dataset (`pems08_canonical`, a US freeway dataset) and the scikit-learn version. Keep `scikit-learn==1.5.2` (the version the artifacts were saved with); other versions may fail to unpickle the optional 15-minute classifier or change results.

Forecast behaviour:
- Readings are resampled to the training cadence: twelve 5-minute buckets ending at the newest reading. If any bucket is empty or the newest reading is older than `FORECAST_MAX_READING_AGE_MINUTES`, the request fails with `422 INSUFFICIENT_READINGS` and a reason, instead of producing a silently wrong forecast.
- The congestion level of a forecast is derived from the predicted speed as a share of the segment's speed limit, which is the same rule the simulator and the demo seed use for live readings. Readings submitted manually through `POST /readings` keep the congestion level the operator sends.
- `confidence_score` is the agreement between the forest's trees for that input. It is not a calibrated probability, and the UI labels it "Model agreement". The models were trained on freeway data, so treat urban forecasts as indicative.

## 21. Maps Provider and Route Integrity
`MAPS_ROUTING_ENABLED=true` makes route travel-time estimates use the maps provider's free-flow duration (OSRM at `MAPS_PROVIDER_URL`) for segments without a live reading. Results are cached per segment geometry for `MAPS_CACHE_TTL_SECONDS`. After any provider failure no further calls are made for 60 s (circuit breaker), and estimates fall back to length divided by the speed limit. Enabling it sends segment coordinates to that provider. The public OSRM demo server is rate-limited and not intended for production, so run your own OSRM or use a licensed provider.

Routes:
- A segment can appear only once per route.
- `total_distance_km` is replaced by the sum of the member segments' lengths whenever segments are added or removed. A manually entered distance therefore holds only until the first segment is added. Removing the last segment keeps the last computed value.
- Setting `ROUTE_CONTIGUITY_MAX_GAP_KM` (for example `0.05`) additionally rejects (422 `ROUTE_NOT_CONTIGUOUS`) a segment that does not start where the previous one ends. Audit existing routes before enabling it.

## 22. Data Retention
Raw readings grow by roughly 115k rows a day with live ingestion (20 segments, one reading every 15 s), and the application never deletes them. Run the retention tool on a schedule once a period has been agreed:
```bash
python scripts/prune_readings.py                          # dry run: shows how many rows would go
python scripts/prune_readings.py --older-than-days 90 --apply --batch-size 5000
```
It deletes in small transactions and always keeps each segment's newest reading. Choose a period at least as long as the longest analytics range users need. Take a backup before the first run.
