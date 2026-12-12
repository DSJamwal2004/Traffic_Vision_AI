# PHASE 0 REMEDIATION REPORT — Traffic_Vision_AI

**Date:** 2026-11-30
**Baseline:** branch `main`, commit `8397a7b` ("chore: prepare production deployment configuration"); working tree clean before changes (only untracked `PROJECT_AUDIT_REPORT.md`, `frontend/playwright-report/`, `frontend/test-results/`).
**Scope:** AUDIT-001, AUDIT-002, AUDIT-003, AUDIT-004 and the Phase 0 part of AUDIT-015 from `PROJECT_AUDIT_REPORT.md` (unchanged; kept as the baseline).
**Nothing was committed, pushed, deployed, migrated or seeded.** No `.env` file was modified. No dependencies were installed into the project.

---

## 1. Executive summary

All five Phase 0 items were implemented with targeted changes that keep the existing router → service → repository architecture, DI style, JWT/RBAC model and API response shapes.

- **AUDIT-001:** the frontend now resolves every request through one function using `VITE_API_BASE_URL` (empty = existing relative/proxy behaviour). The client rejects HTML/non-JSON "success" responses, and `vercel.json` no longer answers `/api/*` with `index.html`.
- **AUDIT-002:** there is now an idempotent first-admin bootstrap CLI (`backend/scripts/create_admin.py`, password via no-echo prompt or stdin only), plus ADMIN-only endpoints to list users, view a user, change roles and (de)activate accounts. The last active ADMIN is protected. Public registration still always yields `PUBLIC_USER`.
- **AUDIT-003:** the hard-coded admin UUID is gone. Live ingestion and the demo seed use the existing `NotificationService` (active ADMIN/TRAFFIC_CONTROLLER recipients) in separate transactions, so a missing recipient or failed notification never discards readings, alerts or predictions.
- **AUDIT-004:** all analytics endpoints now require authentication. History and peak-hours queries are bounded (24 h default, 90/30-day caps that also apply when only one bound is given, a bucket-count cap). History is aggregated in SQL. The summary/heatmap "latest reading per segment" queries no longer scan the entire readings table.
- **AUDIT-015 (Phase 0 subset):** production refuses to start with placeholder/weak JWT secrets or a `*` CORS origin, without leaking the secret. API docs are off by default in production. SQL statement logging cannot be enabled in production. CORS no longer sends credentials.

**Verification:** the backend suite (including 133 new tests) ran in a sandbox: **498 passed, 5 skipped, 15 failed**. The 15 failures are identical to the pre-change baseline and are environmental (see §5). A targeted run with real bcrypt passed. The frontend type-checks with the project's own `tsc`. The new API-client test file ran under Node 22 via a Vitest-compatible shim (21/21) and fails 13/21 against the original client, proving it detects the AUDIT-001 defects.

**Not yet verified:** Vitest/Vite build/oxlint (Windows-only native binaries here), PostgreSQL execution of the new SQL, and any real deployment.

---

## 2. Issue-by-issue status

| Audit ID | Original problem | Implementation | Status | Evidence |
|---|---|---|---|---|
| AUDIT-001 | API base URL: frontend ignored `VITE_API_BASE_URL`; Vercel fallback served `index.html` for API calls | `resolveApiUrl`/`getApiBaseUrl` in `client.ts` (normalised slashes, query preserved, absolute URLs untouched); structured errors with `code` (`NETWORK_ERROR`, `INVALID_RESPONSE`, `HTTP_ERROR`, or backend `error_code`); HTML/invalid-JSON 2xx rejected; non-JSON error bodies never surfaced; 401 logout behaviour unchanged; `vercel.json` fallback excludes `/api/`; env and deploy docs | IMPLEMENTED — NOT FULLY VERIFIED | `tsc -p tsconfig.app.json` exit 0; `client.test.ts` 21/21 under Node 22 shim, 13/21 fail on original client. Vitest, `vite build` and a real Vercel deployment not run. |
| AUDIT-002 | Admin provisioning: no way to create ADMIN/TRAFFIC_CONTROLLER | `scripts/create_admin.py` + `UserService.bootstrap_admin`; `GET /users`, `GET /users/{id}`, `PATCH /users/{id}/role`, `PATCH /users/{id}/status` (ADMIN only, paginated `le=200`); `LastActiveAdminError` → 409 with row locking (`FOR UPDATE` on PostgreSQL); Dockerfile copies `scripts/` | RESOLVED AND VERIFIED (SQLite) | 54 new tests pass (36 API/RBAC + 18 bootstrap). Real-bcrypt run of bootstrap and registration tests passed. PostgreSQL row locking not exercised. |
| AUDIT-003 | Hard-coded UUID `4cb9a4fe-…` caused FK violations | Removed from `ingestion_service.py` and `seed_demo.py` (repo-wide search: 0 occurrences); ingestion → `NotificationService` in a third transaction after readings and alerts commit; seed split into predictions / alerts / notifications commits with a clear message when no recipients exist; new FK-enforcing `fk_test_db` fixture | RESOLVED AND VERIFIED (SQLite with `PRAGMA foreign_keys=ON`) | 10 new tests pass, including a sanity test proving the fixture rejects a bogus FK. The live background loop in `main.py` was not run end-to-end; the service it calls was. PostgreSQL not exercised. |
| AUDIT-004 | Analytics security: 4 public endpoints; up to 1M rows materialised; incomplete range guard | Router-level `get_current_user`; `resolve_time_window` (24 h default, UTC normalisation, single-bound handling, 90-day history / 30-day peak caps); 10,000-bucket cap (`ANALYTICS_RESULT_LIMIT`); `ReadingRepository.get_bucketed_history` (SQL `GROUP BY` epoch bucket); correlated-subquery latest-per-segment for summary/heatmap; existing tests updated to send tokens | IMPLEMENTED — NOT FULLY VERIFIED | 51 new tests pass, including 5,000-reading aggregation cross-checked against Python with `get_all` forbidden. PostgreSQL SQL inspected but **not executed** (`floor(extract(epoch …))`, correlated `LIMIT 1` subquery). Peak-hours `date_trunc` is PostgreSQL-only, so its auth tests stub the repository. |
| AUDIT-015 | Production guards: weak-secret acceptance, public docs, SQL echo, credentialed CORS | `Settings.enforce_production_security` raising `InsecureConfigurationError` (placeholder markers, length, distinct chars, repetition, entropy < 128 bits; `*` origin); `hide_input_in_errors=True`; `docs_enabled` / `API_DOCS_ENABLED`; `sql_echo_enabled` used by engine **and** to silence the `sqlalchemy.engine` logger; `allow_credentials=False` | PARTIALLY RESOLVED | 18 new tests pass. Phase 0 items are done; rate limiting, brute-force protection, python-jose replacement and other credential hardening remain open (§7). |

---

## 3. Files changed

### Frontend
| File | Change | Why | Issue |
|---|---|---|---|
| `frontend/src/api/client.ts` | Added `normalizeBaseUrl`, `getApiBaseUrl`, `resolveApiUrl`, `CLIENT_ERROR_CODES`; `fetchClient` uses resolved URL, content-type-aware parsing, `code` on `ApiClientError` | Central base-URL handling and safe response handling | 001 |
| `frontend/src/api/__tests__/client.test.ts` (new) | 21 Vitest tests | URL, auth, query, 204, non-JSON, network, 4xx/5xx, 401 behaviour | 001 |
| `frontend/vercel.json` | Rewrite source `/((?!api/).*)` | API paths can no longer receive the SPA shell | 001 |
| `frontend/.env.example` | Documented `VITE_API_BASE_URL` (empty locally, required cross-origin, build-time, public) | Correct configuration guidance | 001 |
| `frontend/README.md` | Env, port 3000, real test commands, base-URL and Network-tab verification | Accurate setup docs | 001 |

### Backend — application
| File | Change | Why | Issue |
|---|---|---|---|
| `app/core/config.py` | `InsecureConfigurationError`, `jwt_secret_problems`, production `model_validator`, `api_docs_enabled`, `docs_enabled`, `sql_echo_enabled`, `hide_input_in_errors` | Fail safe on insecure production config | 015 |
| `app/core/database.py` | `echo=settings.sql_echo_enabled` | No SQL echo in production | 015 |
| `app/core/logging.py` | Silence `sqlalchemy.engine` unless SQL echo is allowed | SQLAlchemy logs statements via standard logging even with `echo=False` | 015 |
| `app/core/middleware.py` | `allow_credentials=False` | Bearer tokens don't need credentialed CORS | 015 |
| `app/main.py` | `docs_url`/`redoc_url`/`openapi_url` gated by `docs_enabled`; startup log shows docs state | Docs off in production by default | 015 |
| `app/core/exceptions.py` | `LastActiveAdminError` (409), `AdminBootstrapError`, `AnalyticsResultLimitError` (422) + handlers | Consistent error envelope | 002, 004 |
| `app/schemas/user.py` | `UserRoleUpdate`, `UserStatusUpdate` (`extra="forbid"`) | Validated admin request bodies | 002 |
| `app/repositories/user_repository.py` | `get_all` filters + deterministic ordering (it had no callers); `lock_active_admin_ids` | Admin listing; race-safe last-admin check | 002 |
| `app/services/user_service.py` | `list_users`, `get_user`, `change_role`, `set_active_status`, `bootstrap_admin`, `BootstrapOutcome/Result` | Business rules in the service layer | 002 |
| `app/routers/users.py` | 4 ADMIN endpoints after `/me` | User administration | 002 |
| `app/routers/analytics.py` | Router-level `Depends(get_current_user)`; parameter docs | Authentication on all analytics | 004 |
| `app/services/analytics_service.py` | `resolve_time_window` and limit constants; bounded peak hours; history via DB aggregation | Bounded workloads | 004 |
| `app/repositories/reading_repository.py` | `get_bucketed_history`; correlated-subquery `get_latest_per_segment` / `count_by_congestion_level` | No full-table scans / ORM materialisation on hot paths | 004 |
| `app/services/ingestion_service.py` | Injected `NotificationService`; `_evaluate_alerts` returns new alerts; `_notify` in own transaction | Remove fixed UUID; isolate failures | 003 |

### Backend — scripts, container, tests, docs
| File | Change | Issue |
|---|---|---|
| `scripts/create_admin.py` (new) | Bootstrap CLI | 002 |
| `scripts/seed_demo.py` | `seed_predictions_and_alerts()` with 3 transactions + `NotificationService`; fixed UUID removed | 003 |
| `Dockerfile` | `COPY backend/scripts/ scripts/` so the bootstrap can run in the container | 002 |
| `.env.example` | `API_DOCS_ENABLED`, production secret requirements | 015 |
| `tests/conftest.py` | New additive `fk_test_db` fixture (existing fixtures unchanged) | 003 |
| `tests/test_analytics/test_analytics_router.py` | Existing summary/heatmap/history tests now authenticate | 004 |
| `tests/test_e2e/test_m3_integration.py` | Heatmap call now sends the admin token the test already had | 004 |
| `tests/test_analytics/test_analytics_security.py` (new, 51) | Auth matrix, windows, buckets, aggregation, peak-hours bounds | 004 |
| `tests/test_users/test_admin_user_management.py` (new, 36) | Escalation, RBAC, CRUD, last-admin | 002 |
| `tests/test_users/test_bootstrap_admin.py` (new, 18) | Service + CLI bootstrap | 002 |
| `tests/test_notifications/test_ingestion_notifications.py` (new, 7) | FK-enforced ingestion/notification | 003 |
| `tests/test_seed/test_seed_demo.py` (new, 3) | Seed transaction boundaries | 003 |
| `tests/core/test_security_config.py` (new, 18) | Secret/docs/echo/logger/CORS guards | 015 |
| `docs/AUTHENTICATION.md` | Production guards; administrator provisioning | 002, 015 |
| `docs/API_REFERENCE.md` | Admin user endpoints; analytics auth/windows/errors; corrected history schema (the old example used non-existent field names); docs-in-production note | 002, 004, 015 |

### Repository docs
| File | Change | Issue |
|---|---|---|
| `docs/deployment.md` | Vercel build-time env; production guards; new §8 Initial Administrator; seed behaviour; CORS/SPA notes; smoke test with Network-tab check | 001, 002, 003, 015 |
| `docs/demo-data.md` | Correct seed command; notification behaviour; reset caveat (AUDIT-013) | 002, 003 |
| `README.md` | Correct install/seed commands; admin bootstrap step; frontend port and `VITE_API_BASE_URL` | 001, 002 |

Line endings: each file kept its original style (the repository mixes CRLF and LF); new files follow their directory. `git diff` shows no whole-file churn.

---

## 4. Architecture preservation

- **Preserved:** router → service → repository layering; DI via `Depends`; `require_role`/`get_current_user`; JWT HS256 unchanged; Pydantic schemas; the error envelope (`detail`, `error_code`, `request_id`); polling-based frontend with TanStack Query; every existing endpoint and frontend route; the response models of all changed endpoints (`HistoryBucketRead`, `PeakHourRead`, `AnalyticsSummaryRead`, `HeatmapItemRead`).
- **No new dependencies.** No new infrastructure; the bootstrap is a script, not startup code.

**Intentional contract changes**
1. `summary`, `congestion-heatmap`, `peak-hours` and `segments/{id}/history` now require a token. This matches the documented contract; previously they were public in practice.
2. History/peak hours without dates now cover the last 24 h instead of all data. The UI already labels the history chart "Last 24h". Over-long ranges, ranges where only one bound exceeds the cap, and > 10,000 buckets now return 422.
3. CORS responses no longer include `Access-Control-Allow-Credentials` (the frontend never sends cookies).
4. In production `/docs`, `/redoc` and `/api/v1/openapi.json` return 404 unless `API_DOCS_ENABLED=true`.
5. `ApiClientError` gained an optional `code`; error messages are taken from `detail` only when it is a string.

**Discrepancies between the prompt/audit and the code (code followed)**
- **Missing token returns 403, not 401.** FastAPI's `HTTPBearer(auto_error=True)` produces 403 for a missing header across all protected endpoints, and existing tests assert it (e.g. `test_create_camera_without_token_returns_403`, `test_get_segment_trends_unauthorized`). Invalid/expired tokens return 401. Changing this globally would alter every endpoint's contract and the frontend's 401-logout logic, so the established behaviour was kept and documented.
- `backend/docs/AUTHENTICATION.md` claims login runs `verify_password` even for unknown emails (constant time). The code does not (AUDIT-016, deferred). This was left untouched.
- The audit's Dockerfile review missed that `scripts/` was not copied into the image; fixed as a dependency of AUDIT-002.
- SQLite gives the model's PostgreSQL `UUID` column NUMERIC affinity, so test UUIDs consisting only of digits are corrupted in SQLite tests. The new tests use UUIDs containing letters. This is a test-harness quirk (relevant to AUDIT-017), not a production issue.

---

## 5. Tests executed

### Environment
The project's Windows virtualenv and `node_modules` contain Windows-only native binaries, so they cannot run in the Linux shell available to this session, and no packages could be installed (no network; installation not authorised). Verification therefore used:

- **Backend sandbox:** Python 3.13.18. The project's own pure-Python packages were copied from `backend/.venv` (FastAPI 0.115.6, Starlette 0.41.3, SQLAlchemy 2.0.36, aiosqlite 0.20.0, passlib 1.7.4, python-jose 3.3.0, httpx 0.28.1, pytest 8.3.4, pytest-asyncio 0.24.0, pydantic-settings 2.6.1). Sandbox-provided compiled packages: pydantic 2.13.5 (pinned 2.10.3), greenlet 3.5.6.
  - The sandbox has no Linux `bcrypt` wheel, so a sandbox-only pytest plugin (outside the repository) swaps password hashing to `pbkdf2_sha256` for the bulk run. Real bcrypt was exercised separately (below).
  - Source came from `git archive HEAD` (identical to the working tree, which was clean), excluding the 185 MB model files. After applying the changes, on-disk files were compared to the tested copy: 0 mismatches.
- **Frontend:** Node v22.23.5 and TypeScript 6.0.3 from the project's `node_modules` on the project machine's Linux shell.

### Backend (sandbox, SQLite in-memory)
`cd backend && JWT_SECRET_KEY=<test value> DATABASE_URL=sqlite+aiosqlite:///:memory: APP_ENV=development python -m pytest -p phase0_harness -q`

| Run | Passed | Skipped | Failed |
|---|---:|---:|---:|
| Baseline (unmodified `HEAD`) | 365 | 5 | 15 |
| After Phase 0 | **498** | 5 | 15 |

- **Newly introduced failures: 0.** The failing set is identical before and after.
- The 15 failures are all environmental:
  - 14 ML tests (`test_forecast/*` ×5, `test_ml/test_prediction_engine.py` ×4, `test_ml/test_production_inference.py` ×5) need the excluded `.joblib` artifacts, which also cannot be unpickled with the sandbox's scikit-learn;
  - `test_auth/test_jwt.py::test_bcrypt_prefix` checks for `$2b$`, which the hashing swap removes — it passes with real bcrypt (below).
- **5 skipped** (pre-existing, unchanged): PostgreSQL `date_trunc` tests.
- **Real bcrypt** (`PASSLIB_BUILTIN_BCRYPT=enabled`, pure-Python backend, 12 rounds): `TestPasswordHashing` (incl. `test_bcrypt_prefix`), `test_bootstrap_creates_first_admin`, `test_bootstrap_promotion_requires_account_password`, `test_registration_ignores_client_supplied_role` → **10 passed** (360 s).
- **New test files:** analytics security 51, admin user management 36, bootstrap 18, ingestion notifications 7, seed 3, security config 18 — all passing.
- `python -m compileall` on `app/`, `scripts/`, `tests/`: passed.
- PostgreSQL rendering of the three new/changed queries was compiled and inspected; **not executed**.

### Frontend (project machine)
| Command | Result |
|---|---|
| `node node_modules/typescript/bin/tsc -p tsconfig.app.json --noEmit` | Exit 0. The first run found 17 strict-mode errors in the new test file, which were fixed. |
| `node node_modules/typescript/bin/tsc -p tsconfig.node.json --noEmit` | Exit 0 |
| `client.test.ts` transpiled with `tsc`, run under Node 22 with a Vitest-compatible shim (`import.meta.env` → stubbable global in the harness copy only) | **21 passed, 0 failed** |
| Same tests against `HEAD:frontend/src/api/client.ts` | 8 passed, **13 failed** (confirms the tests detect the original defects) |

### Not executed (run these on your Windows machine / CI)
```bash
# frontend
cd frontend
npm test -- --run          # Vitest: existing 66 frontend tests + 21 new in client.test.ts
npm run lint               # oxlint
npm run build              # tsc -b && vite build
# backend (project venv, real bcrypt + scikit-learn 1.5.2 + model artifacts)
cd backend
python -m pytest -q
# PostgreSQL (disposable DB only), e.g. the CI service:
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/trafficvision_test alembic upgrade head
```
Also not run: ruff (configured in `pyproject.toml`, not installed anywhere available), Playwright, Docker build, any deployment.

---

## 6. Security improvements

- **Production startup guard.** `APP_ENV=production` aborts with a remediation message when `JWT_SECRET_KEY` contains placeholder/example markers, is shorter than 32 characters, has fewer than 10 distinct characters, is a repeated pattern, or is below about 128 bits of estimated entropy; also when `ALLOWED_ORIGINS` contains `*`. The secret is never included in the message, and settings validation errors no longer echo raw input (previously a too-short secret was echoed in the min-length error).
- **API docs** disabled in production by default (explicit `API_DOCS_ENABLED=true` opt-in).
- **SQL logging** cannot be enabled in production: engine echo is off, and the `sqlalchemy.engine` logger is forced to WARNING. This closes the bound-parameter leak path through standard logging that `echo=False` alone did not.
- **CORS:** explicit origins, no credentials.
- **Analytics:** authentication required; DoS vectors bounded (date caps, bucket cap, SQL aggregation, index-friendly latest-reading queries).
- **Identity:** no default or hard-coded administrator. The bootstrap never accepts passwords on argv and never prints passwords, hashes, secrets or the DB URL. Promoting an existing account requires explicit intent plus that account's password. Additional admins are granted only by an authenticated ADMIN. The last active ADMIN cannot be demoted or deactivated (row lock on PostgreSQL). Deactivation takes effect on the next request.
- **Privilege escalation:** regression tests prove that `role` in registration or `PUT /users/me` bodies is ignored.

---

## 7. Outstanding issues

**AUDIT-015 remainder (not resolved):** login/registration rate limiting and brute-force protection; replacing `python-jose` 3.3.0; login timing enumeration and password-change re-authentication (AUDIT-016); token revocation; JWT in `localStorage`.

**Worker management (AUDIT-009) — important before demos:** `entrypoint.sh` still defaults to `WEB_CONCURRENCY=2`. With `TRAFFIC_INGESTION_ENABLED=true` this runs two simulation loops: duplicate readings, and possible duplicate alerts because there is no partial unique index (AUDIT-025). Set `WEB_CONCURRENCY=1` until fixed.

**Deferred Phase 1+ findings:** AUDIT-010 (two alert pipelines; ingestion only alerts on STANDSTILL), AUDIT-011 (escalation notifications suppressed by dedup), AUDIT-012 (insight rules), AUDIT-013 (notifications enum downgrade — the documented reset is now flagged in `docs/demo-data.md`), AUDIT-014 (retention, partitioning, current-state table), AUDIT-016–030.

**AI (deferred):** AUDIT-005 (15 s vs 5 min cadence), AUDIT-006 (PeMS08 domain mismatch, UTC calendar features), AUDIT-007 (congestion taxonomy), AUDIT-008 (constant confidence).

**Database/testing limitations:**
- Nothing was executed against PostgreSQL: `floor(extract(epoch …))` bucketing, correlated `LIMIT 1` subqueries, `SELECT … FOR UPDATE` in the last-admin check, enum behaviour.
- `peak-hours` still depends on `date_trunc`, so its success path is untested on SQLite.
- `fk_test_db` is opt-in; the default `test_db` still has FKs off (AUDIT-017).

**Frontend:** no user-administration UI (the API is documented; managing roles uses curl/HTTP clients, and Swagger is off in production by default). `/profile` is still a placeholder (AUDIT-020).

**Operational notes:**
- With an insecure production config, the container's `alembic upgrade head` step fails first (Alembic loads the same settings), so the log says "Database migration failed" followed by the `InsecureConfigurationError` text.
- Three empty files remain at `.pytest_cache/phase0_*.tgz` (git-ignored cache; deletion was not permitted from this session). Delete them at any time.

---

## 8. Manual configuration required

**Vercel (frontend)**
1. Project → Settings → Environment Variables: `VITE_API_BASE_URL=https://<your-backend-host>` (origin only, no `/api/v1`, no trailing slash) for Production (and Preview if used). Optional: `VITE_MAP_STYLE_URL`.
2. Redeploy — values are baked in at build time.

**Backend production environment (Render or similar)**
- `APP_ENV=production`
- `JWT_SECRET_KEY` — generate with `python -c "import secrets; print(secrets.token_urlsafe(64))"`
- `DATABASE_URL=postgresql+asyncpg://…`
- `ALLOWED_ORIGINS=https://<your-frontend-host>` (exact origin)
- `TRAFFIC_INGESTION_ENABLED=false`; or `true` with `WEB_CONCURRENCY=1`
- Leave `API_DOCS_ENABLED` unset (docs off).
- `DEBUG` may stay false; SQL logging is suppressed regardless.

**Initial administrator bootstrap (once per database, after migrations)**
```bash
# Render Shell inside the backend service (working dir /app), or locally with production env exported:
python scripts/create_admin.py --email <admin-email> --full-name "<name>"
# non-interactive:
printf '%s\n' "$ADMIN_PASSWORD" | python scripts/create_admin.py --email <admin-email> --password-stdin
```
Then grant roles: `PATCH /api/v1/users/{id}/role` with `{"role": "TRAFFIC_CONTROLLER"}` and an admin Bearer token (`GET /api/v1/users` lists ids).

**Backend deployment:** build `backend/Dockerfile` from the repository root (it now includes `scripts/`); migrations run on start.

**Frontend deployment:** Root Directory `frontend`, preset Vite, env vars above.

**Browser verification:** DevTools → Network → filter `api/v1` → log in. `POST …/api/v1/auth/login` must go to the backend origin and return `application/json`.
- A request to the Vercel domain (404) means `VITE_API_BASE_URL` was missing at build time.
- A CORS error means `ALLOWED_ORIGINS` doesn't match the frontend origin exactly.
- `/docs` on the backend should return 404.

**Deployment has not been performed.**

---

## 9. Final acceptance checklist

| Requirement | Result |
|---|---|
| A — Production API calls use the configured backend origin; dev proxy unchanged | ✅ Verified by unit tests (Node shim) and tsc · ⏳ Vitest/build/real deploy pending |
| A — 204, non-JSON, network, 4xx/5xx handling; 401 behaviour preserved | ✅ Verified (Node shim) |
| A — SPA fallback no longer masks API calls | ✅ Implemented (`vercel.json`) · ⏳ not verified on Vercel |
| B — Public registration always `PUBLIC_USER`; escalation attempts ignored | ✅ Verified |
| B — Secure, idempotent first-admin bootstrap (no argv passwords, no secret output, no silent promotion) | ✅ Verified (SQLite; real bcrypt subset) |
| B — ADMIN-only list/get/role/status with pagination, validation, 404s | ✅ Verified |
| B — PUBLIC_USER and TRAFFIC_CONTROLLER rejected | ✅ Verified |
| B — Last active ADMIN protected | ✅ Verified (SQLite) · ⏳ concurrent case on PostgreSQL not tested |
| C — No hard-coded user ids anywhere | ✅ Verified (repo search) |
| C — Fresh DB: readings + alerts persist, no invalid notifications, no FK error | ✅ Verified (FK-enforced SQLite) |
| C — ADMIN / TRAFFIC_CONTROLLER / multiple recipients, no duplicates | ✅ Verified |
| C — Notification failure keeps readings/alerts; seed keeps predictions/alerts | ✅ Verified |
| D — Four endpoints require authentication; all roles can read | ✅ Verified |
| D — Default window, single-bound handling, max range, reversed dates, bucket validation, result cap | ✅ Verified |
| D — DB-side aggregation without ORM materialisation | ✅ Verified on SQLite · ⏳ PostgreSQL SQL not executed |
| D — Summary/heatmap bounded | ✅ Implemented and existing tests pass · ⏳ PostgreSQL plan not measured |
| E — Placeholder/weak secret rejected in production; dev unchanged; secret never echoed | ✅ Verified |
| E — Docs disabled in production, available in development | ✅ Verified |
| E — SQL echo and SQL logging impossible in production | ✅ Verified |
| E — CORS restricted to configured origins, no credentials | ✅ Verified |
| E — Rate limiting / brute-force / dependency replacement | ❌ Outstanding (deferred by scope) |
| Workflow A (production login) | ⏳ Client logic verified; no deployment performed |
| Workflow B (first admin → login → admin endpoint) | ✅ Verified via API tests |
| Workflow C (public registration → reads OK → admin ops rejected) | ✅ Verified |
| Workflow D (simulation → alert → NotificationService), with and without recipients | ✅ Service verified · ⏳ background loop not run live |
| Workflow E (analytics) | ✅ Verified on SQLite (peak hours: auth only) |
| Workflow F (production config) | ✅ Verified via settings/app-factory tests · ⏳ no real production start |

---

## 10. Recommendation

Phase 0 code is complete and has no regressions in the sandbox. **The project can move to Phase 1** once two quick confirmations are done on a fully provisioned machine:
1. `npm test -- --run && npm run lint && npm run build` in `frontend/`, and `python -m pytest -q` in `backend/` with the real virtualenv;
2. ideally, the analytics/admin tests or a smoke run against a disposable PostgreSQL database, because the new SQL has only been executed on SQLite.

Before any demo with live simulation, apply the AUDIT-009 mitigation (`WEB_CONCURRENCY=1`).
