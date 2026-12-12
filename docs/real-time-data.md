# Moving from simulated to real-time traffic data

Today every live reading comes from `SimulatedTrafficProvider` (`backend/app/services/traffic_provider.py`): a random walk seeded from the demo data. Everything downstream already works on real data unchanged: ingestion lease, readings table, alerts, notifications, forecasts and the UI. Only the source changes.

## What a provider must return

Every ingestion tick (`TRAFFIC_SIMULATION_INTERVAL_SECONDS`), the runner calls `get_current_readings()` and expects one `TrafficReadingInput` per segment:

| Field | Needed for | Notes |
|---|---|---|
| `segment_id` | everything | Map each provider location to one of your `traffic_segments` rows. |
| `average_speed_kmh` | congestion level, alerts, speed forecasts | The most important field. |
| `vehicle_count` | volume forecasts, analytics | Vehicles in the interval. |
| `occupancy_percent` | forecast features | Optional; estimate it if the source has none (see below). |
| `congestion_level` | display | Compute with `classify_congestion(speed, segment.speed_limit_kmh)` so it matches forecasts. |

## Data sources, in order of effort

1. **A commercial traffic-flow API.** Fastest route to real speeds.
   - TomTom Traffic Flow (Flow Segment Data) and HERE Traffic (flow) return current speed and free-flow speed for a road point.
   - Google's Routes API returns a traffic-aware travel time; speed = segment length / duration.
   - Query each segment's midpoint (`start_*`/`end_*` coordinates are already stored).
   - These APIs give speed but not vehicle counts or occupancy.
   - Free tiers cap requests per day. 20 segments polled every 5 minutes is about 5,800 requests a day. Check the provider's current limits and terms; a 10–15 minute interval may be needed.
2. **The cameras already registered in the app.** This is the "vision" part of the name.
   - A detector and tracker (for example YOLO with ByteTrack) on each camera stream gives vehicle counts, and speed between two calibrated lines.
   - Push results with `POST /api/v1/readings`, using a `TRAFFIC_CONTROLLER` service account. Duplicate timestamps are rejected (migration 0016), so retries are safe.
   - Counts plus speed cover every model input.
3. **City feeds** (Pune Smart City ITMS/ATMS, police control room). Best data, but it needs a data-sharing agreement.

A practical mix is option 1 for speed on every segment, plus option 2 for counts where cameras exist.

## TomTom: implemented

`TRAFFIC_PROVIDER=tomtom` is built and tested (`backend/app/services/tomtom_provider.py`, tests in `backend/tests/test_ingestion/test_tomtom_provider.py`). It runs in production against the live API (Render + Neon, 300 s interval).

**Turn it on**

1. Create a key at developer.tomtom.com with the Traffic API enabled.
2. Set it in the backend environment. These values are also in `backend/.env.example`:
   ```
   TRAFFIC_INGESTION_ENABLED=true
   TRAFFIC_PROVIDER=tomtom
   TOMTOM_API_KEY=<your key>
   TRAFFIC_SIMULATION_INTERVAL_SECONDS=300
   ```
3. In production, run one dedicated worker (`python -m app.workers.ingestion_worker`) and set `TRAFFIC_INGESTION_EMBEDDED=false` on the web servers, so exactly one process polls TomTom.

**How it works**

- **Requests:** each tick makes one Flow Segment Data request (service v4) per ACTIVE segment, at its calibrated probe point (`probe_latitude`/`probe_longitude`, migration 0018), falling back to the midpoint until the segment is calibrated.
- **Readings:** speed comes from `currentSpeed`. A `roadClosure` flag forces 0 km/h (standstill) only when the measured speed is also below 5 km/h; TomTom sometimes flags closures on lanes while traffic keeps moving, and then the measured speed wins. Congestion is judged against the road's **measured free-flow speed** (`freeFlowSpeed`, stored on the segment as `free_flow_speed_kmh`, migration 0017), not the posted limit. Forecasts use the same reference. In the first live run (Pune, 1 am), free-flow speeds were 21–53 km/h on 40–80 km/h roads, so judging by the limit labelled empty roads as congested.
- **Estimated fields:** TomTom gives no vehicle counts or occupancy, so both are estimated from the drop below `freeFlowSpeed`. The estimate uses the same relation the simulator and seed use. Replace it with camera counts when available.
- **Failures:**
  - A segment whose request fails, or whose `confidence` is below `TOMTOM_MIN_CONFIDENCE`, is skipped for that tick. Nothing is invented.
  - 429 and 5xx responses are retried twice with backoff.
  - A rejected key (403), or no usable data at all, fails the tick, and the runner backs off.
- **Safety:**
  - The key is a `SecretStr`.
  - httpx request logging is muted, because TomTom URLs carry the key.
  - Settings reject `tomtom` without a key, or with an interval under 60 s.

**Known limitations**

- **Query points.** Segments are stored as two endpoints, and the straight-line midpoint can land on a side street.
  - Run `python scripts/calibrate_probe_points.py` (dry run) and then `--apply`. It routes between the endpoints with TomTom Routing, checks points 30/50/70 % along the road, and stores the one on the most important road (`probe_latitude`/`probe_longitude`, migration 0018). It is never worse than the current point.
  - First run: 19 of 20 segments updated, 7 of them onto a more important road (for example, Sayaji to Balewadi moved from a 34 km/h road to the 53 km/h arterial).
  - Run it again after adding or moving segments. `--reset --segment NAME --apply` returns a segment to its midpoint.
  - The script warns when a segment's limit suggests a major road but its endpoints only reach local streets. That is a data problem calibration cannot fix; correct the endpoints (Admin > Segments) or the limit.
  - Fixed on 2026-12-05: the demo data had the NH48 corridor out of order, with Wakad Bridge and Sayaji placed east of the highway. Both were located with TomTom Search, and the real order is Bhumkar, Sayaji, Wakad Bridge, Balewadi. Segments s6–s8 were renamed to match, s14 now starts at the bridge, and three routes were re-linked (see the remediation log). **A deployed database needs the same edits**: Sayaji (18.59948, 73.75493); Wakad Bridge (18.59200, 73.75830); s6 "Bhumkar to Sayaji", s7 "Sayaji to Wakad Bridge", s8 "Wakad Bridge to Balewadi". Then run the calibration script.
- With a 300 s interval the lease TTL defaults to 1200 s. After a restart, data can pause for up to one interval; after a crash, for up to about 25 minutes before a standby takes over.
- Forecasts need 60 minutes of readings, so they mix simulated and real history for the first hour after switching.

**Still to do before relying on it**

- Retrain on your own data.
  - After 3–4 weeks of real readings, add an adapter in `ml/data/adapters/` that reads the `traffic_readings` table.
  - Rebuild features with the same 44-feature schema and retrain with `ml/training/runner.py`.
  - The PeMS08 models and the speed-limit scaling in `prediction_engine.py` are a stop-gap. Models trained on the corridor's own history will be much more accurate.
  - Keep the chronological split; the leakage tests in `ml/tests` apply unchanged.
- Retention: real feeds grow without limit. Schedule `scripts/prune_readings.py` with a chosen period.

## Checks before switching production

- A shadow week: the real provider writes to a staging database while production keeps the simulator. Compare speeds with what the corridor actually looks like.
- Confirm alert thresholds against real speeds, since simulated traffic is smoother than real traffic.
- Update the UI label "Live Simulation" in the header (`TrafficFeedStatus`) and the forecast disclaimer once models are retrained.
