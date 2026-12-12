# PHASE 2 REMEDIATION REPORT — Traffic_Vision_AI

**Date:** 2026-12-01
**Request:** "Complete the project. Review and work upon any discrepancies."
**Scope:** every audit finding still open after Phase 1, plus an independent docs-vs-code and frontend-vs-backend discrepancy audit.

**State:** all changes are uncommitted in the working tree. Nothing was committed, pushed or deployed. No `.env` file was read or written, no production database was touched, and no external service was enabled. Phase 0/1 records (`PHASE_0_…`, `PHASE_1_REMEDIATION_REPORT.md`) are unchanged; `PROJECT_AUDIT_REPORT.md` Appendix R is updated.

---

## 1. Summary

| Finding | Result |
|---|---|
| AUDIT-017 PostgreSQL testing | Configurable test database (`TEST_DATABASE_URL`). CI runs migrations up/down/up and the whole suite on PostgreSQL 16. Locally: every migration and the PostgreSQL-specific SQL executed on a **real PostgreSQL 16 server** |
| AUDIT-013 enum left on downgrade | Reproduced on PostgreSQL, fixed, verified with repeated up/down cycles |
| AUDIT-005 cadence skew | 5-minute resampling (nearest step, jitter-tolerant, ≤ 2 interpolated gaps) plus a freshness rule; clear 422 otherwise |
| AUDIT-006 domain | Partial: local-time features; training domain shown in readiness and UI. Retraining blocked (no network/dataset) |
| AUDIT-007 taxonomy | One rule (speed / limit) for forecasts at all horizons, the simulator and the seed |
| AUDIT-008 confidence | Per-prediction tree agreement; labelled honestly in the UI |
| AUDIT-030 model registry | No half-loaded singleton; back-off; readiness 503; fail fast in production; 503 `FORECAST_UNAVAILABLE` |
| AUDIT-014 growth | Hot path confirmed at 0.5 ms on 1.32M rows (PostgreSQL); operator retention tool |
| AUDIT-015 python-jose | Replaced by PyJWT; existing tokens stay valid |
| AUDIT-021 maps | OSRM integrated, opt-in (off by default) |
| AUDIT-022 amplification | Caps on `route_ids` / notifications; forecast fetch bounded; inference off the event loop; horizons restricted to trained models |
| AUDIT-023 camera delete | Errors propagate; in-use check correct on every database |
| AUDIT-024 route integrity | Unique member (non-destructive migration 0015), derived distance, opt-in contiguity |
| AUDIT-025 de-duplication | Incident lock; IntegrityError → 409. Readings uniqueness needs a data decision |
| AUDIT-026 documentation | Discrepancy audit; API reference rewritten; generated endpoint reference with a drift test; ML docs aligned with model cards |
| AUDIT-027 / 028 / 029 | ML test skip; dev requirements split and frontend CI; request-id sanitising |

**Final backend run** (sandbox, with the real model artifacts staged from the project machine): **659 passed, 1 failed, 5 skipped.**
- The single failure is `test_bcrypt_prefix`: the sandbox harness swaps bcrypt for pbkdf2. The real-bcrypt run passed in Phase 1.
- The **14 ML tests** that failed in every earlier run, for lack of artifacts, now pass.
- The ML package suite (`ml/tests`) passes except one artifact test. That test can't unpickle the *optional* 15-minute classifier with sandbox scikit-learn 1.9.1; the project pins 1.5.2.

**Frontend** (project machine):
- `tsc -p tsconfig.app.json --noEmit` passes.
- 37 logic tests pass: client 21, paging 7, roles 2, profile validation 4, errors 3.
- The React component tests, `vite build` and `oxlint` still need the new Linux CI job (`.github/workflows/frontend-ci.yml`), because `node_modules` holds Windows binaries and no network was available.

---

## 2. How verification was done without a database driver or network

- **Real PostgreSQL 16, no Python driver.** The workspace had PostgreSQL 16 binaries but no Python driver. Migrations were rendered with `alembic --sql` and executed with `psql`.
  - The full chain ran up/down/up/down/up on PostgreSQL.
  - Data migrations ran on seeded legacy data: duplicate system alerts were resolved, event keys backfilled, and both branches of 0015 exercised.
- **Repository SQL on PostgreSQL.** Repository methods were run through a sandbox-only adapter that compiles each SQLAlchemy statement with the PostgreSQL dialect and executes it via `psql`. All 12 checks passed: lease acquire/fence/release on `statement_timestamp()`, upsert `RETURNING`, `ON CONFLICT DO NOTHING`, advisory lock, `FOR UPDATE` with `prefer_system`, atomic `token_version`.
- **Concurrency on PostgreSQL.**
  - 8 concurrent lease grabs produced exactly 1 winner.
  - A second evaluator waited 1.5 s on the advisory lock.
  - 20 concurrent rate-limit upserts returned distinct counts 1..20.
- **Query plan.** `EXPLAIN ANALYZE` of the latest-state query on 1.32M readings took 0.5 ms and used indexes.
- **ML artifacts.** The 7 `.joblib` artifacts (about 160 MB, tracked in git) were staged read-only from the project machine. The random forests load under scikit-learn 1.9.1, with a version warning.
- **PostgreSQL-only tests.** The tests that need PostgreSQL's `date_trunc` were run through a sandbox `date_trunc` shim. That exposed and fixed 3 latent test defects: a missing fixture, an unauthenticated call, and an unencoded `+00:00` in a URL.

---

## 3. Discrepancies found and fixed (independent audit)

**Functional bugs:**
- The admin segment form sent `MAINTENANCE`; the backend value is `UNDER_MAINTENANCE`, so the request got a 422.
- The incident form offered the alert type `OTHER`, which doesn't exist (422).
- Admin forms read an axios-style error shape, so no backend message was ever shown. A new `api/errors.ts` parses the real envelope.
- Forecast horizons outside 15/30/60 were silently answered by another model and labelled with the requested time. They now return 422.
- Missing models gave a 500. They now return 503.
- `TRAFFIC_PROVIDER` was documented as a provider selector but ignored. It is now validated, and only `simulation` is accepted.
- The alert-detail map coloured segments by alert severity instead of congestion level.

**Documentation:**
- `API_REFERENCE.md` sections rewritten from the real schemas: health, cameras, segments, readings, forecast, routes, analytics, notifications/incidents, insights.
- New generated `API_ENDPOINTS.md`; a drift test and a CI check fail if it goes stale.
- Docker Compose instructions referred to a non-existent file; replaced with the real Dockerfile commands.
- `.env.example` reworked: copying it now gives a working development setup, and production values are commented out.
- Corrected throughout: enum lists, migration head, health bodies, test counts, alert rules, ingestion ownership, token revocation, rate limits, maps integration, Node/Python versions.
- ML docs: metrics table regenerated from the model cards. The classifier card's identical validation/test metrics and the Pune "detection intensity" units are flagged.
- Stale code comments and OpenAPI text fixed: "trains on 90 days", "deterministic" simulator, the logout description.

---

## 4. Review findings and corrections

| Round | Scope | Findings | Outcome |
|---|---|---|---|
| Docs audit | All docs, config, frontend↔backend contracts | 7 functional discrepancies; about 60 documentation items | All functional ones fixed; documentation fixed as listed in §3 |
| Code review | Phase 2 code | **Major:** 5-minute bucketing refused real feeds with ±2 s jitter in 85% of trials. Minor: maps failures uncached and sequential; route distance counted deleted segments; registry reload on every request after a failure; cards recorded for unloaded models; UI hid the 422 reason; PyJWT `iat` strictness. Plus nits | All fixed, with regression tests (jitter, interpolation, back-off, negative cache, `verify_iat`) |
| Re-verification | Fixes above | M1 refusal rate 84.8% → 0.0%; all items FIXED except a per-request maps timeout and the route-distance policy | Process-wide circuit breaker added (with test); distance policy documented; verdict **Approve** |

The leeway first used for `iat` also relaxed `exp`; the tests caught this. It was replaced by disabling only the `iat` check, which matches python-jose's behaviour.

**Test changes and why** (none hides a failure):
- `test_forecast_service.py`: hourly-spaced seed data was replaced by 5-minute data, the old 120-minute case became 30 minutes, and new tests cover 422 / 503 / gaps / staleness.
  - Reason: hourly data and arbitrary horizons are exactly the AUDIT-005 / horizon bugs.
- `test_production_inference.py`: the "dedicated classifier" test was replaced by a horizon-consistency test (AUDIT-007).
  - The singleton test now accepts the optional classifier.
  - Resampling tests were added.
- `test_seed_demo.py`: the stub engine accepts the new keyword arguments.
- `test_jwt.py`: imports `JWTError` from `app.core.security` instead of `jose`.
- `test_analytics_router.py`: PostgreSQL-only tests now skip only on SQLite, and their latent defects were fixed.
- `PredictionCenter.test.tsx`, `TrafficExplorer.test.tsx`: label and enum value updates.
- `test_health/test_model_readiness.py` (new) asserts the back-off.

---

## 5. Decisions left to the owner (not done on purpose)

1. **Retrain for the served domain (AUDIT-006) — DECIDED 2026-12-04: keep the PeMS08 models.**
   - The Pune dataset is present locally (`ml/data/raw/india/traffic.zip`, SHA-256 matches the metadata). The Pune pipeline and its tests run: `pytest ml/tests` gave 96 passed.
   - Pune cannot retrain the served models. It records only vehicle counts by class, with no speed and no occupancy. The served 44-feature schema needs speed, volume and occupancy history, and the speed and congestion targets need speed.
   - Training on simulator data would be circular: the models would learn the simulator's own formula.
   - The shipped PeMS08 artifacts were re-scored on the holdout test period (2016-08-22 → 08-31, 454,920 samples) with the pinned sklearn 1.5.2 / numpy 1.26.4. All six regressors reproduce their model-card test MAE and R² exactly.
   - Pune stays a domain-validation study. Forecasts stay labelled as indicative.
   - A real Indian-domain model needs a city feed that includes speed (for example a maps or probe-speed provider).
2. **Readings de-duplication key (AUDIT-025).** A unique `(segment_id, recorded_at)` constraint would require deleting existing duplicate production rows.
3. **Retention period (AUDIT-014).** `scripts/prune_readings.py` is a dry run by default. Choose a period and schedule it.
4. **Maps provider (AUDIT-021).** Enabling it sends coordinates to the provider. The public OSRM demo server isn't meant for production.
5. **Route contiguity (AUDIT-024).** Audit existing routes, then set `ROUTE_CONTIGUITY_MAX_GAP_KM`.
6. **Dependencies (AUDIT-028).**
   - PyJWT is pinned to 2.10.1 but was tested with 2.15.0; there was no network to fetch 2.10.1. The first CI run confirms it.
   - Regenerate `uv.lock` (currently a stub).
   - Consider Git LFS for the model artifacts.
7. **Commit `.github/workflows/frontend-ci.yml`** (new) to enable the frontend CI.

## 6. Deployment notes (in addition to Phase 1)

- **Release note:**
  - `TRAFFIC_PROVIDER` now accepts only `simulation`. Any other value, previously ignored silently, stops the app at startup.
  - Forecast horizons other than 15/30/60 now return 422; previously the nearest model's output was returned with a 200.
  - Route `total_distance_km` follows the member segments' lengths once segments are added.

- **Migration 0015** (route membership) runs with `alembic upgrade head`. If duplicates exist it logs a WARNING and changes nothing.
- **New settings:**
  - `ML_MODELS_REQUIRED`: production default is true.
  - `FORECAST_MAX_READING_AGE_MINUTES`
  - `TRAFFIC_LOCAL_UTC_OFFSET_MINUTES`
  - `MAPS_ROUTING_ENABLED`
  - `MAPS_CACHE_TTL_SECONDS`
  - `ROUTE_CONTIGUITY_MAX_GAP_KM`
  - `READINGS_RETENTION_DAYS` (script only)
  - All are documented in `docs/deployment.md` §6 and §20–22 and in `backend/.env.example`.
- **Model artifacts must be in the Docker build context.** In production the app now refuses to start without them, instead of failing every forecast.
- **Forecasts need recent data.** A demo database without live ingestion stops producing forecasts 15 minutes after seeding; the UI now shows the reason.
- **Predictions stored before this release** keep their old constant confidence values.
- **Install dependencies.** Production installs `requirements.txt` (PyJWT replaces python-jose). Development and CI use `requirements-dev.txt`.

## 7. Files changed this phase

See `AUTONOMOUS_REMEDIATION_LOG.md` (Phase 2 table) and `git status`. All files were applied after an integrity check: 154 of 154 targets matched their expected prior state, and none of the 13 new files pre-existed. Untouched: `Claude outputs/`, `frontend/playwright-report/`, all `.env` files.

---

## 8. Phase 3 hardening (2026-12-01, "continue without stopping")

Remaining items that needed no owner decision. Same cycle as Phase 2: implement, test, independent review, corrections, integrity-checked apply. Nothing committed.

| Item | Change | Evidence |
|---|---|---|
| Notification isolation (Phase 1/2 deferral) | `notify_alert_event` wraps each recipient in a SAVEPOINT. A provider exception marks only that notification `FAILED`; a database error rolls back only that recipient. The caller's pending changes are flushed first, outside the handler, and a failure that breaks the whole transaction is re-raised instead of being logged per recipient. Delivery is documented as at-least-once. | `tests/test_notifications/test_notification_isolation.py` (4). All of them fail on the previous loop |
| AUDIT-025 readings (non-destructive part) | `POST /readings` returns **409 `DUPLICATE_READING`** for an exact `(segment_id, recorded_at)` instant, in any UTC offset. Submissions per segment are serialised with the existing advisory lock (PostgreSQL), and `recorded_at` is stored in UTC. No migration; existing duplicates untouched. | `test_exact_duplicate_reading_is_rejected`; PostgreSQL `EXPLAIN ANALYZE`: composite index scan, 0.53 ms on 1.32 M rows; equality across `+05:30`/UTC confirmed |
| Readiness | `ingestion: {enabled, owner_active}` without the owner's identity. It is informational: a failing lease query gives `owner_active: null` and never a 503. | 2 tests in `test_health/test_model_readiness.py` (incl. naive-datetime reload and failure path) |
| Legacy `PredictionEngine.predict()` | Unsupported horizon raises `InvalidForecastHorizonError` before feature work, instead of silently using the 15-min model | `test_unsupported_horizon_is_rejected_not_snapped` |
| Accessibility | 35 form labels are now programmatically tied to their controls (`htmlFor`/`id`). Filters and search have `aria-label`s. `ConfirmDialog` is a labelled `alertdialog` with an accessible loading state. `ReportIncidentModal` is a labelled `dialog` with an error `role="alert"`. The new `useModalDialog` hook gives initial focus (Cancel / first field), keeps Tab inside, closes on Escape unless busy, and restores focus. | `tsc` exit 0 on the device; `__tests__/ModalDialog.a11y.test.tsx` 3/3 pass under jsdom (React 19 + Testing Library) via a Node harness, and 0/3 on the old component. Vitest itself can't start in the device's Linux VM (Windows-only bundler binding). CI runs it normally |

**Review.** An independent reviewer reported 0 Critical, 0 High, 1 Medium, 4 Low and 5 Nits. The following were fixed:
- the Medium: the readiness ingestion query could turn into a false "database disconnected" 503;
- 2 Lows: outer flush errors were mis-logged, and there was a duplicate-reading race;
- 3 Nits: the naive-datetime path was untested, the horizon check came late, and the horizon raise had no test;
- the dialog focus/Escape gap.

These were accepted and documented:
- at-least-once delivery (a transactional outbox remains a design option);
- SQLite cannot model an outer rollback around a savepoint, so the isolation tests prove per-recipient behaviour. PostgreSQL's `ROLLBACK TO SAVEPOINT` semantics are standard.

**Suite.** Run in the sandbox with the real model artifacts: **668 passed, 1 failed, 5 skipped.** The failure is the known harness-only bcrypt-prefix check (the sandbox swaps bcrypt for pbkdf2). The API reference `--check` passes.

**Behaviour changes to note in the release.** A retried identical manual reading now gets 409 instead of a second row. `recorded_at` in responses is UTC (same instant). Readiness JSON gains `ingestion`.

**Owner decisions taken under the delegated authority (2026-12-01):**
- **Readings unique key (§5 item 2): done, non-destructively.** Migration `0016` creates `uq_traffic_readings_segment_recorded_at` only when no duplicates exist; otherwise it changes nothing and logs a WARNING. Verified on PostgreSQL 16: created and enforced on a clean database, skipped with the data intact when a duplicate pair exists, downgrade and re-upgrade idempotent. A concurrent identical request that passes the application check now gets 409 from the index instead of a 500 (`test_database_key_catches_a_concurrent_duplicate`).
- **Retention (§5 item 3):** the documented default stays 90 days and `scripts/prune_readings.py` stays dry-run unless `--apply` is passed. No scheduled deletion is enabled.
- **Maps provider (item 4): left off.** Enabling it sends coordinates to an external service.
- **Route contiguity (item 5): left off.** It needs an audit of production routes.
- **Not possible here (items 1 and 6):** Pune retraining and the lockfile need network access.

Still for the owner: items 1, 4, 5, 6, 7, the PyJWT CI confirmation, and reviewing and committing the changes.
