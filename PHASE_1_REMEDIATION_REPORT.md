# PHASE 1 REMEDIATION REPORT — Traffic_Vision_AI

**Date:** 2026-11-30
**Scope:** AUDIT-009, 010, 011, 012, 018, 019, 020, 016, 015 (Phase 1A–1C), the Phase 1D integration review and a Phase 2 gap analysis.
**State of the repository:** all changes are uncommitted in the working tree. Nothing was committed, pushed or deployed. No `.env` file was read or modified, and no production database was touched.

---

## 1. Summary

| Task | Finding | Result |
|---|---|---|
| 1 | AUDIT-009: duplicate ingestion loops | **Resolved — verified (SQLite + offline PostgreSQL SQL).** Database lease with fencing, plus an optional dedicated worker. |
| 2 | AUDIT-010: divergent alert pipelines | **Resolved — verified (SQLite + offline SQL).** One `AlertEvaluatorService` for simulated and manual readings. |
| 3 | AUDIT-011: suppressed escalation/incident notifications | **Resolved — verified.** Event-keyed notifications with database uniqueness. |
| 4 | AUDIT-012: insight engine | **Resolved — verified.** Correct trend hour; only ACTIVE alerts count. |
| 5 | AUDIT-018: client-side active-alert filtering | **Resolved — verified** (backend tests, `tsc`, frontend logic tests; React component tests not executable here). |
| 6 | AUDIT-019: PUBLIC_USER operator calls | **Resolved — verified** (`tsc`, logic tests; React component tests not executable here). |
| 7 | AUDIT-020: Profile page placeholder | **Resolved — verified** (`tsc`, validation tests; React component tests not executable here). |
| 8 | AUDIT-016: account security | **Resolved — verified.** Bcrypt-specific cases also passed with real bcrypt. |
| 9 | AUDIT-015: rate limiting / brute force | **Resolved — verified with environment limits** (SQLite; PostgreSQL upsert behaviour verified by rendered SQL and review only). |
| 1D | Integration review (11 workflows) | All 11 traced; 5 new end-to-end tests plus existing suites. |

**Final backend run:** **603 passed, 15 failed, 5 skipped.**
- The 15 failures are exactly the pre-existing environmental baseline from Phase 0: 14 ML tests need `.joblib` model artifacts that are not in the repository, and `test_bcrypt_prefix` fails only because the sandbox test harness swaps bcrypt for pbkdf2.
- No new failures. Phase 1 added about 110 backend tests.

**Frontend:**
- `tsc -p tsconfig.app.json --noEmit` passes on the project machine (whole app, including tests).
- 34 logic-level tests pass in a Node harness: client 21, paging 7, roles 2, profile validation 4.
- The React component tests (Vitest + jsdom), `vite build` and `oxlint` could not be run, because `node_modules` contains Windows-only native bindings and only a Linux shell was available.

---

## 2. Issues addressed

### 2.1 AUDIT-009: only one ingestion owner (Task 1)

**Root cause:** every Uvicorn worker ran the application lifespan, and the lifespan started an independent simulation loop. `entrypoint.sh` defaults to `WEB_CONCURRENCY=2`, so the default deployment ran two loops that wrote duplicate readings and alerts.

**Implementation:**
- **Lease table** `background_job_leases` (migration `0010`). `JobLeaseRepository.try_acquire` is a single conditional `UPDATE`: the caller wins only if the lease is free, already its own, or expired, and `rowcount == 1` decides.
  - On PostgreSQL, lease times use the database clock (`statement_timestamp()`), so the result is immune to host clock skew and does not shrink during long transactions.
- **Fencing:** before each commit of a tick, `confirm_and_extend` re-checks ownership inside the same transaction and locks the lease row until commit. A tick whose lease was lost mid-way is rolled back (`IngestionFencedError`) and never double-writes.
- **`IngestionRunner`**, a reusable loop:
  - It acquires or renews the lease each interval and ingests only while it is the owner.
  - It resets provider state on an ownership change and backs off exponentially on errors (capped at 60 s).
  - It releases the lease on shutdown, with a bounded timeout.
- **Two deployment modes:**
  - *Embedded* (default): each web worker runs a lease-guarded runner, which is safe for any `WEB_CONCURRENCY`.
  - *Dedicated worker:* `python -m app.workers.ingestion_worker`, with SIGTERM/SIGINT handling and a Windows fallback. It exits with code 2 when ingestion is disabled.
- **Shutdown:** `stop_runner_task` gives a stuck tick a grace period, then cancels it. The post-cancel wait and the lease release are both bounded, so a hung database cannot block shutdown.
- **Config validation:** the TTL must exceed the interval (validated at startup). The default TTL is `max(60 s, 4 × interval)`.

**Tests:** `tests/test_ingestion/test_ingestion_ownership.py` (17), covering:
- lease exclusivity and expiry;
- an 8-way concurrent acquisition with exactly one winner;
- two runners where only the owner ingests;
- takeover after the owner dies;
- **two real OS processes** that never ingest the same tick;
- a lease lost mid-tick, where the tick is rolled back;
- commit-guard refusal;
- bounded shutdown when the tick or the release hangs;
- lifespan embedded and non-embedded modes.

### 2.2 AUDIT-010: one authoritative alert pipeline (Task 2)

**Root cause:** the simulated ingestion path had its own alert rules: STANDSTILL only, no HEAVY, no auto-resolve, and a different notification path. Manual readings used `AlertEvaluatorService`, with different rules again.

**Implementation:** `AlertEvaluatorService.evaluate()` is the single rule set, and both sources call it.
- **Severity mapping:** HEAVY → HIGH, STANDSTILL → CRITICAL.
- **Escalation:** severity rises as congestion worsens and is never lowered automatically.
- **Recovery** (FREE_FLOW, LIGHT or MODERATE) auto-resolves *system-generated* alerts only. Operator-created alerts are never auto-resolved, and escalating one changes only its severity, never the operator's text.
- **Concurrency (reviewer round 1):** evaluation is serialized per segment with a PostgreSQL transaction-scoped advisory lock. A partial unique index `uq_alerts_active_system_congestion` (migration `0012`) allows at most one active system congestion alert per segment.
  - Migration 0012 first resolves existing duplicates (keeping the newest) under `LOCK TABLE … SHARE ROW EXCLUSIVE`.
- **Back-dated readings (reviewer round 1):** a manual reading changes live alert state only if it is the newest for its segment and no older than `ALERT_EVALUATION_MAX_READING_AGE_MINUTES` (default 60). The per-segment lock is taken *before* that check (reviewer round 2).
- **Operator alerts (reviewer round 2):** the evaluator always manages its own system alert, even when an operator has created a newer congestion alert on the same segment.
- **Ingestion transactions:** each tick runs as three transactions, each committed through the fencing guard:
  1. readings;
  2. alert state changes;
  3. notifications. A notification failure is logged and cannot roll back alert state.

**Tests:** `tests/test_alerts/test_alert_pipeline_parity.py`. An identical 10-step reading sequence fed through simulation and through manual submission produces **identical alert and notification histories**. Further cases cover operator alerts, the unique-index invariant, back-dated and back-filled readings, and an operator alert coexisting with the system alert.

### 2.3 AUDIT-011: event-aware notifications (Task 3)

**Root cause:** `UNIQUE(recipient_user_id, alert_id)` meant only the first notification for an alert could ever be stored, so escalations and incident updates were silently dropped.

**Implementation:** each notification carries an `event_key`, and uniqueness is now `UNIQUE(recipient_user_id, event_key)` (migration `0011`, which backfills `<alert_id>:CREATED`).

| Event | Key |
|---|---|
| Created | `<alert_id>:CREATED` |
| Escalated | `<alert_id>:ESCALATED:<severity>:<alert.updated_at µs>` |
| Updated | `<alert_id>:UPDATED:<hash(title, description, severity)>:<alert.updated_at µs>` |

- Processing the same alert state again yields the same key, so no duplicate is created.
- A re-escalation after a manual downgrade, or an A→B→A incident edit, is a new event.
- Identical incident re-reports are no-ops.
- Inserts are race-safe: `INSERT … ON CONFLICT DO NOTHING RETURNING`.
- Recipients are active ADMIN and TRAFFIC_CONTROLLER users; inactive users and public users get nothing.

**Tests:**
- escalation notifies every recipient once;
- repeated processing creates (2, 0, 0) notifications;
- re-escalation after a downgrade notifies again;
- A→B→A incident edits;
- the database constraint itself;
- inactive recipients and the no-recipient case.

### 2.4 AUDIT-012: insight engine (Task 4)

**Root cause:** the engine read `hourly_trends[-1]`, which is always 23:00 UTC because the list is ordered by hour of day. It also counted resolved and dismissed alerts as current incidents.

**Implementation:**
- `select_latest_trend()` picks the current UTC hour, or else the most recent hour with data, wrapping past midnight.
- The evidence text names the hour that was actually used.
- Only `status=ACTIVE` alerts are considered.

**Tests:** 10 new tests (pure function plus a real-database alert table). **Four behavioural tests were run against the original service and fail there**, proving they detect the bug.

### 2.5 AUDIT-018: server-side active-alert filtering and pagination (Task 5)

**Root cause:** the Dashboard, Traffic Explorer and Alerts pages loaded the newest 100 alerts and filtered them in the browser. An older active alert behind 100 newer resolved ones was invisible, and counts were wrong. The AI report had the same truncation.

**Implementation:**
- **Backend:**
  - The list response contract is unchanged; a new `X-Total-Count` header carries the filtered total and is exposed through CORS.
  - Ordering is stable (`created_at`, then `id`).
  - A shared filter helper is used for both the list and the count queries.
  - The AI report reads all active HIGH/CRITICAL alerts through an unpaginated, narrow query.
- **Frontend:**
  - `useAlerts(segmentId, filters)` sends filters to the server.
  - The Dashboard requests `status=ACTIVE&limit=5`, and the Operations panel requests `status=ACTIVE`.
  - The Alerts page uses `useAlertsPage`: 50 per page, previous/next navigation, an exact "x–y of N" footer, and a reset to page 1 on filter change in the same render (reviewer round 2).
  - Stale placeholder rows are dimmed while the next page loads.
  - The invalid `OTHER` type option was removed, because the backend enum has no such value.
  - `apiClient.getPage` refuses to invent a total when the header is missing.

**Tests:**
- Backend `test_alert_pagination.py`: totals, disjoint and complete pages even with equal timestamps, the CORS-exposed header, and a 121-alert case where the old query misses the only CRITICAL alert.
- Frontend `paging.test.ts`, and an updated `AlertsWorkspace.test.tsx`.

### 2.6 AUDIT-019: role-aware dashboard queries (Task 6)

**Root cause:** `InsightsPanel` and `OperationsPanel` called the operator-only insights endpoint for every role, so PUBLIC_USER sessions showed "Insight unavailable" after a 403.

**Implementation:**
- `api/roles.ts` (`isOperatorRole`) mirrors the backend `require_role(TRAFFIC_CONTROLLER, ADMIN)`.
- `useInsights(segmentId, isAuthorized)` follows the existing `useSegmentTrends` pattern, and both panels show an explanatory message instead of an error.
- Role state comes from `useAuth`, so logout and role changes re-render through the existing `['user','me']` query.
- The reviewer audited every operator-only GET and mutation against the frontend hooks and found no remaining ungated calls.

**Tests:** `roles.test.ts`, `InsightsPanel.test.tsx`, and PUBLIC_USER/TRAFFIC_CONTROLLER cases in `TrafficExplorer.test.tsx`.

### 2.7 AUDIT-020: Profile page (Task 7)

**Implementation:** `pages/Profile.tsx` replaces the placeholder and uses the existing `GET/PUT /users/me` endpoints; no new endpoints were added.
- **Account section:** email, role, active and verified status, and member-since date. No IDs, hashes or tokens are shown.
- **Display-name form:** client-side validation; on success the cached user is updated in place.
- **Password form:** current, new and confirm fields. Client-side rules mirror the backend: letter and digit, at least 8 characters, at most 72 UTF-8 bytes, and different from the current password.
  - A wrong current password shows a field error and keeps the session.
  - Success signs the user out and redirects to `/login` with a notice, because the server has revoked every token.
- **States:** loading, expired-session and network error states are handled. 422 messages are mapped from the backend's actual `errors[].message` shape.

**Tests:** `profile-validation.test.ts` (executed) and `Profile.test.tsx` (component test, written but not executable here).

### 2.8 AUDIT-016: account security (Task 8)

- **Password change:**
  - `current_password` is required (schema validator, 422 if missing) and verified; a wrong value returns **400 `INVALID_CURRENT_PASSWORD`**, which is not 401, so the session is not logged out.
  - Success increments `users.token_version`.
- **Token revocation:**
  - Tokens carry a `tv` claim, and `get_current_user` rejects any mismatch with 401. Tokens without the claim (issued before the upgrade) are valid only while the version is 0, so the upgrade itself logs nobody out.
  - Deactivation also bumps the version, so reactivation does not bring old tokens back.
  - The increment is an atomic SQL `UPDATE … SET token_version = token_version + 1` (reviewer round 2: no lost updates under concurrency).
  - Roles are read from the database on each request, so demotions apply immediately.
- **Enumeration:** unknown emails are verified against a lazily created dummy hash from the active `CryptContext`, so timing and the generic 401 match a wrong password. Log lines for failed logins no longer include the email.
- **72-byte bcrypt boundary:** registration and password change reject passwords over 72 UTF-8 bytes with an explicit message; nothing is silently truncated. Login is not restricted, so existing users are unaffected.
- **Token storage decision:** keep the `localStorage` bearer token and add an enforced CSP plus security headers in `frontend/vercel.json`.
  - The CSP uses `script-src 'self'`, with no inline scripts or `eval` (verified against `index.html` and the source).
  - An httpOnly-cookie migration was rejected for this phase: it needs CSRF tokens, credentialed CORS and cross-site cookie configuration, and the task forbids an incomplete migration.
  - The trade-off is documented in `backend/docs/AUTHENTICATION.md`.
- **New migration:** `0013` (`users.token_version`, default 0).

**Tests:** `tests/test_auth/test_account_security.py` (15), covering:
- password change: missing or wrong current password, no logout on a wrong password, all sessions revoked on success;
- token claims: legacy tokens, malformed `tv` types, concurrent revocations;
- role change effective immediately, and expired tokens;
- the dummy-hash path and identical errors;
- the 72/73-byte and multibyte boundaries.

The bcrypt-specific cases were re-run with real bcrypt (`PHASE0_REAL_BCRYPT=1`): 5 passed.

### 2.9 AUDIT-015: rate limiting and brute-force protection (Task 9)

**Hosting analysis:** the documented targets (Render, Heroku, ECS, VPS) run multiple workers and possibly replicas behind a load balancer, with no Redis.
- An in-memory limiter would not protect them, so counters are stored in the shared PostgreSQL database.
- No dependency was added. `python-jose` is untouched; its replacement is tracked separately (§9, P2-8).

**Implementation** (`services/rate_limiter.py`, `rate_limit_buckets` table, migration `0014`):
- **Counters:** fixed windows, atomic `INSERT … ON CONFLICT DO UPDATE … RETURNING count`. Increments are committed immediately, so a later rollback cannot undo them.
- **Rules (all configurable):**

  | Rule | Default |
  |---|---|
  | Login attempts per client IP | 30 / 5 min |
  | Failed logins per (email, IP) | 10 / 15 min |
  | Failed logins per email across all IPs | 50 / 15 min |
  | Registrations per IP | 10 / hour |
  | Wrong current password per user | 5 / 15 min |

  Administrator bootstrap is CLI-only and therefore out of reach of HTTP abuse. No other unauthenticated high-risk endpoints exist.
- **Failure budgets are reserved before verification** and refunded on success (reviewer round 2, major). A burst of parallel guesses cannot exceed the budget, and successful logins never consume it.
- **429 responses:** `Retry-After` (exposed through CORS) and the generic `RATE_LIMITED` message, with no email, IP or counts. Responses are identical for known and unknown emails.
- **Privacy:** keys are HMAC-SHA256 values of rule and identifier; raw IPs and emails are never stored.
- **Client IP:** `RATE_LIMIT_TRUSTED_PROXY_HOPS` controls `X-Forwarded-For` trust. All header lines are considered, the right-most trusted entry is used, IPv6 is grouped by /64 and IPv4-mapped addresses are folded (reviewer round 2).
- **Cleanup:** opportunistic deletion of expired windows.

**Tests:** `tests/test_auth/test_rate_limiting.py` (21 functions, 30 cases), covering:
- throttling and recovery after the window, per email, per IP, per registration and per password change;
- no cross-account effects, and successful logins not charged;
- attacker IP versus victim IP, and inactive accounts not charged;
- hashed storage, cleanup, and the disabled mode;
- parallel reservations across three independent engines admitting exactly the limit;
- client-IP parsing, including spoofing attempts, multiple header lines and IPv6;
- `Retry-After` readable cross-origin.

---

## 3. Files modified and created

There are 61 modified tracked files and 21 new files relative to the Phase 0 state (`git diff --stat`: about 2,630 insertions and 390 deletions), plus the new documentation files. The full list with verification is in §10.

---

## 4. Architectural decisions

1. **Database lease for ingestion ownership** rather than only a separate worker, so that defaults are safe with any worker count. The dedicated worker is available and documented.
2. **PostgreSQL advisory locks plus a partial unique index** for alert de-duplication. The lock prevents races; the index is the backstop and also documents the invariant.
3. **Event keys with a state version** for notifications, instead of dropping uniqueness.
4. **A response header (`X-Total-Count`)** for pagination totals, so the JSON list contract stays unchanged for existing clients.
5. **Token-version revocation** in the user row rather than a JWT deny-list: no extra infrastructure, and it covers password change and deactivation.
6. **localStorage plus a strict CSP** instead of a partial cookie migration (§2.8).
7. **Database-backed fixed-window rate limiting** with failure-budget reservation: works across workers and replicas with the existing stack and adds no Redis.

---

## 5. Test commands and outcomes

| Command (sandbox) | Outcome |
|---|---|
| `pytest -p phase0_harness -q` (full backend; SQLite in-memory; pbkdf2 swap) | **603 passed, 15 failed (baseline only), 5 skipped** |
| `PHASE0_REAL_BCRYPT=1 PASSLIB_BUILTIN_BCRYPT=enabled pytest tests/test_auth/test_account_security.py -k "72_bytes or dummy or unknown_email"` | 5 passed (real bcrypt) |
| `alembic upgrade 0009:head --sql` / `alembic downgrade 0014:0009 --sql` (PostgreSQL dialect, offline) | Clean SQL; single head `0014` |
| Original `insight_service.py` against the new insight tests | 4 behavioural tests fail, as intended |

| Command (project machine) | Outcome |
|---|---|
| `node node_modules/typescript/bin/tsc -p tsconfig.app.json --noEmit` | Exit 0 |
| Node harness: `client.test`, `paging.test`, `roles.test`, `profile-validation.test` | 21 + 7 + 2 + 4 passed |

**Baseline failures (unchanged since before Phase 0):**
- 14 × `tests/test_ml/*`: model `.joblib` artifacts absent.
- `tests/test_auth/test_jwt.py::TestPasswordHashing::test_bcrypt_prefix`: sandbox hashing swap. It passes with real bcrypt on a normal install.

---

## 6. Review findings and corrections

Three independent read-only reviews were run.

| Round | Scope | Material findings | Outcome |
|---|---|---|---|
| R1 | Tasks 1–3 | 5 major: no fencing, local clock, concurrent duplicate alerts, back-dated readings drive live state, escalation overwrote operator text. 7 minor: ESCALATED key dedup after downgrade, A→B→A, partial notification failure, TTL config crash, hung shutdown, stale repo method, undeclared index. | All fixed except the partial-notification outbox (deferred, §9) |
| R2 | Tasks 1–3 corrections | Operator alert shadowing the system alert, check-then-lock race, unbounded release on shutdown, `now()` = transaction start, rolling-deploy race in 0012, import-time test timestamps | All fixed; latent `ON DELETE SET NULL` case documented (§8) |
| R3 | Tasks 4–9 | **Major:** parallel requests bypassed failure budgets. Minor: spoofable multi-line XFF, IPv6 rotation, sustained victim lockout (docs understated it), non-atomic token bump, filter-change stale page, `Retry-After` not exposed | All fixed |
| R3-verify | R3 corrections | All 7 confirmed FIXED; all tasks ACCEPT. Two new minors (a refund after a database error could mask the original exception; a global-budget 429 charged the pair budget) | Both fixed with regression tests (`refund_after_error` rolls back first and never raises) |

**Test modifications made because of intentional contract changes (none hide failures; the reviewer confirmed this):**
- `test_alert_repository.py`: extra active alerts use other types, because of the new unique index.
- `test_m3_integration.py`: recent timestamps, because of the freshness rule.
- `test_ai_report.py`: the mock moved to the new repository call.
- `test_me.py`: sends `current_password`.
- `test_admin_user_management.py`: an old token is rejected after deactivation and reactivation.
- `test_ingestion_notifications.py`: a stub method was renamed; it previously passed for the wrong reason.
- `AlertsWorkspace.test.tsx`: mocks `useAlertsPage`.

---

## 7. Phase 1D integration review

| # | Workflow | Evidence |
|---|---|---|
| 1 | Admin login → user management → role change | `test_admin_user_management.py`; role change applies to existing tokens immediately (`test_role_change_takes_effect_without_new_token`) |
| 2 | Public registration → login → permitted access | `test_phase1_workflows.py::test_public_registration_login_and_permitted_access`; frontend role gating (Task 6) |
| 3 | Simulation → ingestion → readings → alert → notification | `test_phase1_workflows.py::test_simulation_to_alert_to_notification_to_active_views` (over HTTP) |
| 4 | Manual reading → same rules | `test_manual_readings_follow_the_same_rules`; parity test (identical histories) |
| 5 | Escalation → notification | Workflow 3 test (one escalation notice per recipient; replay is a no-op) |
| 6 | Incident update → notification | `test_incident_updates_notify_recipients` |
| 7 | Active alert → Dashboard → Explorer → Alerts page | Server-side `status=ACTIVE` plus totals (workflow 3 test); frontend hooks and pagination (Task 5) |
| 8 | Profile → update → re-authentication | `test_profile_and_password_change_lifecycle`; Profile page signs out after a password change |
| 9 | Password change → old token rejected → new login | Same test plus `test_password_change_revokes_existing_tokens` (two devices) |
| 10 | Rate-limited login → 429 → normal login after the window | `test_rate_limiting.py` (time-controlled clock) |
| 11 | Multiple web workers → one ingestion owner | `test_ingestion_ownership.py` (two OS processes; embedded lifespan) |

---

## 8. Remaining limitations and security concerns

- **No PostgreSQL run.** Migrations 0010–0014, the advisory lock, `FOR UPDATE`, `statement_timestamp()` and the upsert `RETURNING` were validated by offline SQL rendering, SQLite execution and code review only. Verify with:
  ```bash
  docker run --rm -d -p 5433:5432 -e POSTGRES_PASSWORD=test postgres:16
  DATABASE_URL=postgresql+asyncpg://postgres:test@localhost:5433/postgres alembic upgrade head
  alembic downgrade 0009 && alembic upgrade head
  ```
  Then run the ingestion, alert and rate-limit tests against that database (AUDIT-017).
- **Frontend tests not executed:** the React component tests, `vite build` and `oxlint` require the Windows native bindings. Run on the project machine:
  ```bash
  npm run test -- --run && npm run build && npm run lint
  ```
- **CSP:** `connect-src`/`img-src https:` is permissive enough for CARTO and a configurable API origin. Pin both once the deployment hosts are fixed. After deploying, check the browser console for CSP violations on the map page.
- **Rate limiting:**
  - With `RATE_LIMIT_TRUSTED_PROXY_HOPS=0` behind a load balancer, all users share one per-IP budget. Set it to `1` on Render/Heroku/ALB.
  - A distributed attacker can keep re-exhausting one user's global failure budget (50 per 15 min).
  - Fixed windows allow bursts at window boundaries.
- **Pre-existing:** a deactivated account with the correct password receives 403 `ACCOUNT_INACTIVE` (not 401), which confirms that the account exists.
- **Latent:** `alerts.created_by ON DELETE SET NULL` would turn a hard-deleted user's active CONGESTION alerts into "system" alerts and could hit the unique index. No API route hard-deletes users today.
- **Notifications:** a provider failure for one recipient within a batch is logged and does not roll back alert state, but there is no per-recipient retry/outbox yet.
- **Dependencies:** `python-jose` is unmaintained and has advisories; it is still in use, with HS256 pinned.

## 9. Deployment requirements

1. **Back up the database**, then let `entrypoint.sh` run `alembic upgrade head` (0010 → 0014). Migration 0012 resolves duplicate active system congestion alerts and briefly locks `alerts`.
2. **Set `RATE_LIMIT_TRUSTED_PROXY_HOPS=1`** when the API sits behind one load balancer.
3. **Ingestion layout:** choose one.
   - Keep the embedded default; any `WEB_CONCURRENCY` is safe.
   - Run `python -m app.workers.ingestion_worker` as a separate service, with `TRAFFIC_INGESTION_EMBEDDED=false` on the web service.
4. **Users must sign in again after changing their password.** Existing sessions are otherwise unaffected by the upgrade.
5. **Redeploy the frontend** so the CSP headers, Profile page and pagination take effect.

All variables are documented in `docs/deployment.md` (§6, §15, §18, §19) and `backend/.env.example`.

---

## 10. Final git diff review

All Phase 1 changes are confined to the files below. They were produced in a sandbox copy of the Phase 0 tree and applied to the project after confirming that every target file still matched its Phase 0 content: 81 of 81 matched, and none of the new files pre-existed. Untouched user items: `Claude outputs/`, `frontend/playwright-report/`, every `.env` file, and `.pytest_cache/`.

**Backend, application code:**
- core: `core/config.py`, `core/exceptions.py`, `core/middleware.py`, `core/security.py`
- `main.py`
- models: `models/__init__.py`, `models/alert.py`, `models/notification.py`, `models/user.py`; **new** `models/job_lease.py`, `models/rate_limit.py`
- repositories: `repositories/alert_repository.py`, `repositories/notification_repository.py`, `repositories/user_repository.py`; **new** `repositories/job_lease_repository.py`, `repositories/rate_limit_repository.py`
- routers: `routers/alerts.py`, `routers/auth.py`, `routers/users.py`
- schemas: `schemas/auth.py`, `schemas/user.py`
- services:
  - modified: `services/alert_evaluator.py`, `services/alert_service.py`, `services/analytics_service.py`, `services/auth_service.py`, `services/incident_service.py`, `services/ingestion_service.py`, `services/insight_service.py`, `services/notification_service.py`, `services/reading_service.py`, `services/traffic_provider.py`, `services/user_service.py`
  - **new:** `services/ingestion_runner.py`, `services/rate_limiter.py`
- `dependencies/auth.py`
- **new** workers: `workers/__init__.py`, `workers/ingestion_worker.py`

**Backend, migrations (new):** `0010_background_job_leases.py`, `0011_notification_event_keys.py`, `0012_unique_active_system_congestion_alert.py`, `0013_user_token_version.py`, `0014_rate_limit_buckets.py`

**Backend, tests:**
- **new:**
  - `test_ingestion/test_ingestion_ownership.py`, `test_ingestion/_ingestion_process.py`
  - `test_alerts/test_alert_pipeline_parity.py`, `test_alerts/test_alert_pagination.py`
  - `test_insights/test_insight_trend_and_alerts.py`
  - `test_auth/test_account_security.py`, `test_auth/test_rate_limiting.py`
  - `test_e2e/test_phase1_workflows.py`
- **modified:** `test_alerts/test_alert_repository.py`, `test_e2e/test_m3_integration.py`, `test_analytics/test_ai_report.py`, `test_users/test_me.py`, `test_users/test_admin_user_management.py`, `test_notifications/test_ingestion_notifications.py`

**Frontend:**
- modified:
  - `src/App.tsx`
  - api: `src/api/client.ts`, `src/api/queries.ts`, `src/api/auth.ts`
  - pages: `src/pages/Login.tsx`, `src/pages/Alerts/AlertsWorkspace.tsx`, `src/pages/Dashboard/ActiveAlertsPanel.tsx`, `src/pages/Dashboard/InsightsPanel.tsx`, `src/pages/TrafficExplorer/SegmentDetail/OperationsPanel.tsx`
  - `vercel.json`
- **new:** `src/api/alerts-query.ts`, `src/api/roles.ts`, `src/api/profile-validation.ts`, `src/pages/Profile.tsx`
- tests:
  - **new:** `src/api/__tests__/paging.test.ts`, `src/api/__tests__/roles.test.ts`, `src/api/__tests__/profile-validation.test.ts`, `src/__tests__/InsightsPanel.test.tsx`, `src/__tests__/Profile.test.tsx`
  - modified: `src/__tests__/TrafficExplorer.test.tsx`, `src/pages/Alerts/AlertsWorkspace.test.tsx`

**Documentation and configuration:** `docs/deployment.md`, `backend/docs/API_REFERENCE.md`, `backend/docs/AUTHENTICATION.md`, `backend/.env.example` (an example template, not an environment file).

**Reports:** **new** `PHASE_1_REMEDIATION_REPORT.md`, `AUTONOMOUS_REMEDIATION_LOG.md`; `PROJECT_AUDIT_REPORT.md` gains an appended "Appendix R. Remediation Status". The original findings are unchanged.

---

## 11. Phase 2 gap analysis and prioritized backlog

This is a gap analysis against the original audit. No Phase 2 work has been started.

| Priority | ID | Work item | Audit refs | Why now |
|---|---|---|---|---|
| **P2-1** | PostgreSQL-backed test job and CI | AUDIT-017 | Phase 1 relies on PostgreSQL-only behaviour (advisory locks, partial indexes, `RETURNING` upserts, `statement_timestamp`) that SQLite cannot exercise. Add a `postgres:16` service in CI, run the migrations up and down, and run the ingestion, alert, rate-limit and `date_trunc` tests (5 currently skipped). |
| **P2-2** | ML feature cadence and domain alignment | AUDIT-005, 006 | Resample live 15 s readings to the 5-minute training cadence; document or retrain for the urban domain; fix the timezone and segment-ID features. Predictions are currently out of distribution. |
| **P2-3** | One congestion taxonomy across classifier, simulator and alerts | AUDIT-007 | The 15-minute classifier cannot output LIGHT and ignores speed limits; alert rules now depend on consistent levels. |
| **P2-4** | Real prediction confidence; model health in readiness | AUDIT-008, 030 | Replace the constant R²-derived confidence; make partial registry loads fail readiness. |
| **P2-5** | Readings retention and hot-path queries; readings de-duplication | AUDIT-014, 025 (rest) | Partition or prune `traffic_readings`; replace full-table window functions with a latest-reading table or bounded scans; add idempotency for readings and a unique index for incident alerts. |
| **P2-6** | Migration hygiene | AUDIT-013 | Drop the `notification_status` enum on downgrade; fix the documented reset procedure; add a downgrade test in the P2-1 job. |
| **P2-7** | Request amplification | AUDIT-022 (rest) | Cap `route_ids`; batch or parallelise AI-report insight generation; move model inference off the event loop. |
| **P2-8** | Dependency and artifact management | AUDIT-015 (jose), 027, 028 | Migrate `python-jose` → `PyJWT` (HS256 pinned; small change); pin and vendor ML artifacts; remove the network download from ML tests; add `pip-audit`/`npm audit` to CI. |
| **P2-9** | Maps/traffic-API integration decision | AUDIT-021 | Either wire the provider adapters behind configuration or remove the dead code and update the specification. |
| **P2-10** | Smaller robustness items | AUDIT-023, 024, 029 | Narrow the camera-delete exception handling; enforce route contiguity and ordering; validate `X-Request-ID` (length and charset). |
| **P2-11** | Notification outbox and alert hysteresis | Phase 1 deferrals | Per-recipient delivery retries; hysteresis to stop alerts flapping at level boundaries. |
| **P2-12** | Frontend quality | Audit §5 | Run Vitest, build and lint in CI on Linux (regenerate the lockfile for cross-platform native bindings); accessibility pass (focus order, colour contrast, ARIA on map controls); tighten the CSP hosts. |
| **P2-13** | Observability and operations | Audit §12 | Structured metrics for ingestion ownership and lag, rate-limit hits and notification failures; database backup and restore runbook. |

Recommended order: **P2-1 first**, because it de-risks everything already shipped. Then P2-8 (jose), P2-5, P2-2/3/4 (the ML block) and P2-6, followed by the rest.
