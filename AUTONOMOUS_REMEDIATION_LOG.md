# AUTONOMOUS REMEDIATION LOG — Phase 1

Durable execution record. "Current state" holds the newest checkpoint; task rows are updated after every accepted task.

## Current state
- **Current task:** none. Phase 2 ("complete the project") is complete and applied to the project working tree. Nothing is committed.
- **Final checkpoint (2026-12-01):**
  - Backend with the real ML artifacts: **660 passed / 1 failed / 5 skipped**. The failure is environmental (pbkdf2 harness swap).
  - The 14 ML-artifact baseline failures now pass.
  - Migrations 0001→0015 executed up/down/up on a real PostgreSQL 16 server.
  - Frontend `tsc` passes and 37 logic tests pass on the project machine.
  - Generated API reference is current.
- **Reviews:** docs/contract discrepancy audit (all functional items fixed); Phase 2 code review (1 major + 7 minor, all fixed); re-verification **Approve**.
- **Owner decisions pending:** see `PHASE_2_REMEDIATION_REPORT.md` §5 (Pune retraining, readings uniqueness, retention period, maps provider, contiguity, lockfile/LFS, committing `frontend-ci.yml`).

## Environment / method (unchanged from Phase 0)
- **Backend tests:** sandbox Python 3.13 with the project's own pure-Python packages. An out-of-repo plugin swaps password hashing to pbkdf2 for speed; real bcrypt is checked separately with `PHASE0_REAL_BCRYPT=1`.
  - Command: `cd backend && JWT_SECRET_KEY=… DATABASE_URL=sqlite+aiosqlite:///:memory: APP_ENV=development python -m pytest -p phase0_harness -q`
- **Migrations:** `alembic upgrade 0009:head --sql` (offline, PostgreSQL dialect).
- **Frontend:**
  - `tsc -p tsconfig.app.json --noEmit` on the project machine.
  - Logic-level tests via Node 22 and a Vitest-compatible shim.
  - React component tests cannot run here.

## Task table

| Task | Status | Files changed | Tests | Review | Remaining blockers |
|---|---|---|---|---|---|
| 1 · AUDIT-009 single ingestion owner | RESOLVED AND VERIFIED (SQLite + offline SQL) | models/job_lease.py, repositories/job_lease_repository.py, services/ingestion_runner.py, workers/ingestion_worker.py, services/traffic_provider.py, services/ingestion_service.py, core/config.py, main.py, alembic 0010 | tests/test_ingestion/test_ingestion_ownership.py — 17 passed: lease exclusivity, 8-way race, 2 real OS processes, takeover, fencing mid-tick, bounded shutdown | 2 rounds. R1: no fencing, local clock, TTL crash, hung shutdown → fixed. R2: unbounded release, `now()` = transaction start → fixed | PostgreSQL run of lease SQL |
| 2 · AUDIT-010 unify alert evaluation | RESOLVED AND VERIFIED (SQLite + offline SQL) | services/alert_evaluator.py, services/ingestion_service.py, services/reading_service.py, repositories/alert_repository.py, models/alert.py, core/config.py, alembic 0012 | tests/test_alerts/test_alert_pipeline_parity.py: sim ≡ manual history, operator alerts, unique-index invariant, back-dated readings, system alert preferred | R1: concurrent duplicates, back-dated readings, operator text overwrite → fixed. R2: operator alert shadowing the system alert, check-then-lock race → fixed | PostgreSQL advisory-lock run |
| 3 · AUDIT-011 event-aware notifications | RESOLVED AND VERIFIED | services/notification_service.py, repositories/notification_repository.py, models/notification.py, services/incident_service.py, alembic 0011 | escalation × recipients, idempotent replays, re-escalation after downgrade, A→B→A incident edits, DB constraint, inactive recipients | R1: dedup key suppressed re-escalation → fixed (updated_at version) | Partial-failure outbox deferred (Phase 2) |
| 4 · AUDIT-012 insight engine | RESOLVED AND VERIFIED | services/insight_service.py | tests/test_insights/test_insight_trend_and_alerts.py — 11 tests; 4 behavioural tests proven to FAIL on the original code | self-review | — |
| 5 · AUDIT-018 active-alert filtering | RESOLVED AND VERIFIED (tsc + logic tests; component tests not runnable) | backend: repositories/alert_repository.py, services/alert_service.py, routers/alerts.py (X-Total-Count), core/middleware.py (expose header), services/analytics_service.py (AI report no longer truncated at 100). frontend: api/client.ts (getPage, parseTotalCount), api/alerts-query.ts, api/queries.ts (useAlerts filters, useAlertsPage), Alerts workspace pagination, Dashboard/OperationsPanel use status=ACTIVE | tests/test_alerts/test_alert_pagination.py (4), test_ai_report mock updated to the new repo call; frontend api/__tests__/paging.test.ts, AlertsWorkspace.test.tsx | R3: stale page on filter change → fixed | React component tests not runnable here |
| 6 · AUDIT-019 PUBLIC_USER dashboard | RESOLVED AND VERIFIED (tsc + logic tests; component tests not runnable) | api/roles.ts, api/queries.ts (useInsights(segmentId, isAuthorized)), Dashboard/InsightsPanel.tsx, OperationsPanel.tsx | api/__tests__/roles.test.ts, __tests__/InsightsPanel.test.tsx, TrafficExplorer.test.tsx RBAC cases | R3: no remaining ungated operator calls | React component tests not runnable here |
| 7 · AUDIT-020 Profile page | RESOLVED AND VERIFIED (tsc + validation tests; component tests not runnable) | pages/Profile.tsx, api/profile-validation.ts, api/auth.ts (updateMe), App.tsx, Login.tsx (notice) | api/__tests__/profile-validation.test.ts (4, executed); __tests__/Profile.test.tsx (written, not executable) | R3: ACCEPT | React component tests not runnable here |
| 8 · AUDIT-016 account security | RESOLVED AND VERIFIED | models/user.py, alembic 0013, core/security.py, core/exceptions.py, schemas/auth.py, schemas/user.py, services/auth_service.py, services/user_service.py, repositories/user_repository.py, dependencies/auth.py, frontend/vercel.json (CSP), docs | tests/test_auth/test_account_security.py (15; bcrypt cases also with real bcrypt: 5 passed); test_me.py and test_admin_user_management.py updated for contract changes | R3: non-atomic token bump → fixed | PostgreSQL run |
| 9 · AUDIT-015 rate limiting | RESOLVED AND VERIFIED (SQLite + offline SQL) | models/rate_limit.py, repositories/rate_limit_repository.py, services/rate_limiter.py, alembic 0014, core/config.py, routers/auth.py, routers/users.py, dependencies/auth.py, core/middleware.py | tests/test_auth/test_rate_limiting.py (30 cases incl. 3-engine parallel reservation) | R3 major (check-then-count race) + 3 minors → fixed; R3-verify: 2 minors → fixed | PostgreSQL run; set RATE_LIMIT_TRUSTED_PROXY_HOPS behind a proxy |

## Test-file modifications and why (none hide a failing implementation)
- `tests/test_alerts/test_alert_repository.py`: extra *active* alerts on one segment now use non-CONGESTION types. The new partial unique index forbids two active system CONGESTION alerts per segment; these tests exercise listing/filtering/counting, not congestion semantics.
- `tests/test_e2e/test_m3_integration.py`: fixed 2026-01-01 timestamps replaced by recent ones computed per test (same 15-minute gap). Readings older than `ALERT_EVALUATION_MAX_READING_AGE_MINUTES` intentionally no longer change live alert state.
- `tests/test_analytics/test_ai_report.py`: the mock now feeds the same alerts through `get_active_segment_severities` (the AI report no longer uses the paginated `get_all`).
- `tests/test_notifications/test_ingestion_notifications.py`: stub method renamed to `notify_alert_event` (it had been passing for the wrong reason).
- `frontend/src/pages/Alerts/AlertsWorkspace.test.tsx`: the module mock provides `useAlertsPage` (the workspace no longer calls `useAlerts`); same alert fixtures plus a server-side filter/paging test.

## Phase 2 task table

| Item | Status | Evidence |
|---|---|---|
| AUDIT-017 PostgreSQL testing | RESOLVED (CI) + verified locally via psql | conftest `TEST_DATABASE_URL`; CI runs migrations up/down/up and the suite on PostgreSQL; 4 PostgreSQL-only tests fixed (missing fixture, unauthenticated call, URL encoding) and run via a date_trunc shim |
| AUDIT-013 enum on downgrade | RESOLVED AND VERIFIED (real PostgreSQL) | reproduced, fixed (`DROP TYPE IF EXISTS`), up/down cycles pass |
| AUDIT-005 cadence | RESOLVED AND VERIFIED | 5-minute resampling + freshness; 240×15 s readings = 5-minute aggregates; gaps rejected (422) |
| AUDIT-006 domain | PARTIALLY RESOLVED | local-time calendar features; training domain shown in readiness and UI; Pune retraining not applicable (no speed/occupancy in Pune data); PeMS08 artifacts re-verified 2026-12-04 — see PHASE_2 report §5.1 |
| AUDIT-007 taxonomy | RESOLVED AND VERIFIED | speed/limit ratio for forecasts (all horizons), simulator and seed |
| AUDIT-008 confidence | RESOLVED AND VERIFIED | tree agreement varies per input; UI labelled "Model agreement" |
| AUDIT-030 model registry | RESOLVED AND VERIFIED | no partial singleton; readiness 503 when required models are missing; fail fast in production |
| AUDIT-014 growth/hot paths | RESOLVED | latest-state query 0.5 ms on 1.32M rows (PostgreSQL EXPLAIN ANALYZE); `scripts/prune_readings.py` (dry run by default) |
| AUDIT-015 python-jose | RESOLVED AND VERIFIED | PyJWT; legacy tokens decode both ways; alg pinned; `exp`/`sub` required |
| AUDIT-021 maps | RESOLVED (opt-in) | OSRM wired behind `MAPS_ROUTING_ENABLED` (off), cache + fallback; no external calls in tests |
| AUDIT-022 amplification | RESOLVED | route_ids ≤ 10, notifications limit ≤ 200, forecast fetches ~75 min, inference in a thread pool |
| AUDIT-023 camera delete | RESOLVED AND VERIFIED | ORM count, errors propagate; linked camera → 409 (old check missed it on SQLite) |
| AUDIT-024 route integrity | RESOLVED (contiguity opt-in) | unique member (0015, non-destructive), derived distance; contiguity behind `ROUTE_CONTIGUITY_MAX_GAP_KM` |
| AUDIT-025 dedup | RESOLVED for alerts/incidents; readings dedup DEFERRED | incident advisory lock; IntegrityError → 409; a readings unique key would require deleting duplicate production rows (decision needed) |
| AUDIT-027 ML test download | RESOLVED | consistent skip |
| AUDIT-028 deps/artifacts | PARTIALLY RESOLVED | requirements-dev split, Playwright output ignored; real lockfile and Git LFS for 185 MB models need network/repository decisions |
| AUDIT-029 X-Request-ID | RESOLVED AND VERIFIED | sanitised (8–64 chars `[A-Za-z0-9._-]`) |

## Deferred (documented, Phase 2)
- ~~Per-recipient notification outbox~~ — per-recipient isolation done in Phase 3 (SAVEPOINT per recipient; delivery at-least-once). A transactional outbox remains optional.
- Alert flapping hysteresis.
- `alerts.created_by ON DELETE SET NULL`: hard-deleting a user (no API route does this today) would turn their CONGESTION alerts into "system" alerts and could hit the unique index.
- PostgreSQL-backed CI (AUDIT-017) to execute migrations 0010–0012, advisory locks and lease SQL for real.

## History
- 18:35 — Baseline: working tree identical to Phase 0 output (verified file by file); sandbox checkpoint commit `phase0 applied`.
- 18:50 — Task 1: lease-based ownership, shared `IngestionRunner`, dedicated worker `python -m app.workers.ingestion_worker`; embedded mode kept but lease-guarded.
- 19:30 — Tasks 2–3 implemented; parity and notification tests passing. Review round 1: 5 major, 7 minor findings.
- 20:15 — Round-1 corrections: fencing (commit guard), DB clock, advisory lock + partial unique index (0012), freshness rule, operator-safe escalation, versioned event keys, no-op duplicate incidents, TTL validator, bounded shutdown.
- 20:40 — Task 4 tests (proven to fail on original code). Task 5 backend (X-Total-Count, stable order, unbounded AI-report severity scan).
- 20:55 — Review round 2: majors confirmed fixed; minors fixed (system alert preferred, lock before newest check, bounded release, statement_timestamp, LOCK TABLE in 0012, per-test e2e timestamps). Suite 549/15 baseline/5.
- 21:05 — Task 5 frontend, Task 6 frontend written.
- (Phase 1 entries continue in PHASE_1_REMEDIATION_REPORT.md.)
- 2026-11-30 21:03 — User: "complete the project; review and work upon any discrepancies". Phase 2 started.
- 21:10–23:30 — Real PostgreSQL 16 verification (psql), AUDIT-013 reproduced and fixed, CI on PostgreSQL, ML block (005/006/007/008/030), PyJWT, 021–029, retention tool.
- 2026-12-01 — Discrepancy audit fixes, generated API reference, Phase 2 code review and corrections, re-verification Approve, integrity-checked apply.
- 2026-12-01 01:49 — User: "continue without stopping". Phase 3: notification isolation, 409 DUPLICATE_READING (non-destructive), readiness ingestion block, legacy horizon check, accessibility (labels, dialogs, focus/Escape). Review: 0 Critical/High, 1 Medium + 4 Low + 5 Nits → fixed or documented. Suite 668 passed / 1 harness-only / 5 skipped; device tsc 0; jsdom a11y tests 3/3 (0/3 on old code). Details: PHASE_2_REMEDIATION_REPORT.md §8.
- 2026-12-01 09:03 — User delegated full authority. Migration 0016 (readings unique key, non-destructive), verified on PostgreSQL 16; owner decisions on retention/maps/contiguity recorded as left safe-by-default.
- 21:30 — Task 8: token_version + tv claim (0013), current_password (400 INVALID_CURRENT_PASSWORD), dummy-hash login, 72-byte validation, CSP headers. Task 7: Profile page. Task 9: DB-backed rate limiter (0014).
- 21:50 — Device: tsc exit 0; Node-harness logic tests 34/34. Phase 1D: test_phase1_workflows.py (5). Integrity check: 81/81 target files on the project match the Phase 0 state.
- 22:05 — Review R3 (Tasks 4–9): 1 major + 6 minor → fixed (reserve/refund budgets, multi-line XFF, IPv6 /64, (email, IP) + global budgets, atomic token bump, filter page reset, Retry-After exposed). R3-verify: all FIXED, all tasks ACCEPT; 2 new minors → fixed. Suite 603/15 baseline/5.
- 22:15 — Deliverables written; applied to the project working tree; nothing committed.
- 2026-12-04 — Repo check vs GitHub: local main = origin/main (8397a7b, CI green); all remediation work uncommitted. Pune dataset present (checksum OK); ML tests 96 passed; shipped PeMS08 models re-scored on the test split and match their cards exactly. Decision: keep PeMS08 models, no Pune retrain (schema needs speed/occupancy).
- 2026-12-05 — Live run on PostgreSQL 18 (fresh DB `trafficvision_run`): migrations up/down/up, demo seed, admin bootstrap, backend + frontend driven in a browser.
  - **Forecast domain fix.** Forecasts ignored the road's speed scale: every segment was pulled toward 75–85 km/h; a 40 km/h road was forecast at 62–79 km/h; 30–80% of forecasts exceeded the limit.
    - Fix: `prediction_engine.py` maps speeds onto the training scale by limit ratio (`TRAINING_REFERENCE_SPEED_LIMIT_KMH` = 104.6, the 65 mph PeMS08 limit) and maps the forecast back.
    - Backtest on 7 days of seeded history (13,260 windows per horizon): MAE 13.1/23.2/30.2 → 4.1/4.9/6.0 km/h at 15/30/60 min; forecasts above the limit 30–80% → 0%.
    - Persistence is still slightly better on simulator data (3.7/4.2/5.2), so forecasts stay labelled indicative.
    - Regression test: `test_forecasts_respect_the_road_speed_scale` (fails 3/4 on the old code).
  - `scripts/seed_demo.py`: seeded readings now carry occupancy (same mapping as the live simulator); before, every seeded reading had NULL occupancy, read as 0%.
  - `core/database.py`: `hide_parameters=True`. With DEBUG=true, SQL echo was logging bound parameters, including bcrypt hashes (seen during the `create_admin.py` run).
  - Frontend: Prediction Center and Traffic Explorer clipped content below the `lg` breakpoint (the forecast column collapsed to 10 px). Fixed-height layout now applies only at `lg`; narrower screens scroll the page.
- 2026-12-05 — UI redesign and real-time data.
  - UI: design tokens (graphite and sign-blue scales, Barlow/Doto bundled), status-board KPIs (GSAP, reduced motion respected), shared congestion palette (LIGHT was green/blue/lime in different places), sidebar/login/brand mark, duplicated page titles removed.
  - TomTom provider: `TRAFFIC_PROVIDER=tomtom` (`services/tomtom_provider.py`, `provider_factory.py`). Counts and occupancy are estimated from the speed drop. 12 tests run against a mocked API; it has not been run against the live API (needs a key).
  - `/api/v1/health` now reports `traffic_feed` {enabled, source, interval_seconds}. The header labels the source and judges staleness against the real interval (it was a fixed 60 s, which would flag a 300 s feed as delayed most of the time).
  - httpx/httpcore loggers muted: httpx logs full request URLs, and TomTom URLs carry the key.
  - Session-expiry bug: after a 401 the token was cleared but the auth context never re-rendered, so the app stayed on the dashboard, polling without credentials (403 loop). Reproduced in the browser on the old code and fixed with session state in `AuthContext`.
- 2026-12-05 01:02 — First live TomTom run (user's Evaluation key, stored in git-ignored backend/.env).
  - 20/20 segments returned data in 2.3 s.
  - Found: congestion judged against the posted limit labelled empty night-time roads MODERATE/HEAVY (free-flow speeds were 21–53 km/h on 40–80 km/h roads). Fix: migration 0017 `traffic_segments.free_flow_speed_kmh` plus `TrafficSegment.reference_speed_kmh`, used by the provider, forecasts and the route fallback. After the fix, 19 segments were FREE_FLOW and 1 LIGHT (correct for 1 am).
  - Known: midpoint snapping (Wakad Bridge to Sayaji matched a local road); failover delay with a 300 s interval. Backend 689 passed, 5 skipped.
- 2026-12-05 — Query-point calibration.
  - Migration 0018 adds `probe_latitude`/`probe_longitude`. `TrafficSegment.query_point` is used by the TomTom provider.
  - `scripts/calibrate_probe_points.py` (dry run by default) routes between the endpoints and keeps the point on the most important road. Applied to the dev DB: 19 of 20 updated, 7 onto a more important road.
  - Wakad Bridge to Sayaji is flagged: both endpoints are on local streets, so its stored coordinates or its 80 km/h limit need correcting. Migration verified up/down/up on PostgreSQL. 9 new tests.
- 2026-12-05 — Wakad/Sayaji corridor corrected (user-approved). TomTom Search placed Sayaji Hotel at 18.59954,73.75513 and Wakad Bridge at 18.5920,73.7583, both on NH48; the real order is Bhumkar, Sayaji, Wakad Bridge, Balewadi.
  - Dev DB, through SegmentService/RouteService in one transaction with a contiguity check:
    - s6 renamed "Bhumkar to Sayaji" (0.27 km), s7 "Sayaji to Wakad Bridge" (1.07 km), s8 "Wakad Bridge to Balewadi" (2.45 km); s14 starts at the bridge (4.68 km).
    - The Wakad Underpass camera moved to the bridge.
    - Routes re-linked: inserted s7 in "Hinjewadi to University (Aundh)", removed it from "Wakad to University (Baner Rd)", appended it to "Wipro to Wakad (Phase 2)". All 6 routes are contiguous.
    - Recalibrated: the three highway segments are FRC1 at 53 km/h (s7 was a 21 km/h local street).
  - Seed updated to match.
  - Two bugs fixed along the way:
    1. Moving a segment's endpoints left its calibrated point and free-flow speed stale. Both are now cleared.
    2. A segment length change never re-totalled its routes (RouteService only did so on membership changes). `SegmentRepository.recalculate_route_distances`. 3 tests.
  - The map's default centre was Delhi (flashed before fitting to the data); it is now Pune.
- 2026-12-05 — UI audit fixes.
  - Accent rule: purple removed. Section icons are neutral, actions use sign blue, indigo marks AI content only. Chart colours moved to the new palette (4 charts). Notifications background evened out.
  - Duplicate titles removed (Route Intelligence panel, Admin). Admin pages are titled "Manage cameras/segments/routes"; the admin tab bar shows only below `lg`.
  - Alerts filters no longer overflow on phones (0 elements past 375 px); defaults read "Any status/severity/type".
  - Readable place names: `placeLabel` fallback in 6 views; seed `NODE_LABELS`; dev DB endpoints relabelled. Segments sorted alphabetically in the shared query.
  - Useful first views:
    - Dashboard opens on the busiest segment (worst level, then slowest relative to its free-flow speed).
    - From the `md` breakpoint up, Alerts opens the newest alert, Admin opens the first item, and Routes opens the first route. Admin forms still start empty for "new".
  - Per-page browser tab titles and a "Skip to main content" link.
  - Peak Hours chart: the audit's "dots without a line / flat bars" was the paused-animation artifact of a hidden preview pane, not a bug. The data range is 100–630 vehicles.
  - Frontend 129 passed (6 new); backend seed tests 6 passed.
- 2026-12-12 — Inner-page design pass and full verification (user: "design pass, every feature working, push if all tests pass").
  - Shared primitives (`components/ui/primitives.tsx`: Button, StatusPill, Stat, FactGrid, EmptyState, TimeAgo) and global `.field`/`.btn` styles. All forms and buttons are unified; uppercase micro-labels, 10 px text and decorative shadows are removed app-wide.
  - Pages rebuilt:
    - Alerts: severity-edged list; incident sheet with a facts grid.
    - Notifications: grouped by day, with Mark all as read.
    - Analytics: figure strip, horizontal congestion chart, accessible tabs; segment names instead of IDs; segment dropdown instead of a raw UUID box.
    - Reports: period presets, printable report document, AI findings.
    - Routes: route-line cards; travel time on a message board; ranked comparison bars.
    - Predictions: forecast summary, model-agreement meter, labelled horizon group.
    - Traffic detail: speed against the usual speed.
    - Admin: real buttons instead of clickable divs; facts grid.
    - Register: matches Login.
  - Bugs found and fixed while verifying:
    - Duplicate Congestion legend that drew "Light" in blue.
    - Screen-reader-only labels stretched the document and scrolled the whole app.
    - Headings, divs and paragraphs inside buttons (invalid HTML).
    - Deactivated account (403 ACCOUNT_INACTIVE) left the session running; the client now signs out.
    - TomTom roadClosure flag on moving traffic produced 0 km/h and false critical alerts; the measured speed now wins unless traffic has stopped.
    - Ingestion lease was renewed only once per tick (25 min failover at a 300 s interval); it is now renewed on a ≤15 s heartbeat with a 60 s TTL. Measured takeover after a hard kill: 52 s.
  - Verification:
    - API run-through: 73/73 checks across all 66 endpoints (scripted; test data cleaned up; test account deactivated).
    - UI: incident report/resolve/delete; camera create/delete; both reports; route comparison.
    - Suites: backend 703 passed, 5 skipped; ML 96 passed; frontend 131 passed, tsc clean, lint passes, build succeeds; Playwright smoke 1 passed.
