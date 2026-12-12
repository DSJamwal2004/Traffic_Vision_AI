# Demo Dataset

This document details the deterministic demo dataset utilized by Traffic Vision AI.

## Purpose

The demo dataset provides a robust, pre-populated environment that allows developers, evaluators, and stakeholders to immediately interact with the system without needing to provision physical infrastructure or external API keys. It allows testing of analytical aggregations, route intelligence, and machine learning models with realistic data distributions.

## Geographic Scope

The data focuses on a high-traffic corridor in **Pune, Maharashtra, India** (specifically the Hinjewadi to Wakad region). 
- **Context:** REAL world geographic coordinates.

## Infrastructure

The backend seeding script generates the following infrastructure:
- **11 Cameras** placed at critical junctions.
- **21 Traffic Segments** (road links connecting junctions).
- **7 Routes** (logical paths spanning multiple segments).

## Traffic History (Synthetic)

To populate the dashboards, Analytics views and forecasts, the system seeds deterministic historical traffic data (5-minute steps, diurnal profiles in local IST time). The forecast models are pre-trained on PeMS08; the seed does not train them.
- **Readings:** ~40,000+ historical `TrafficReading` records.
- **Intervals:** Readings represent a dense time-series.
- **Characteristics:** The data is procedurally generated using sine waves and added noise to simulate realistic diurnal patterns, distinct morning/evening rush hours, and localized congestion events. 
- **Context:** SYNTHETIC telemetry.

## Predictions & Alerts (Generated)

During the seeding process or active simulation, the system also generates higher-order data:
- **Up to 63 Traffic Predictions** (21 segments × 15/30/60 minutes): generated through the `PredictionService` right after seeding. Forecasts need readings from the last 15 minutes, so later forecasts require live ingestion (`TRAFFIC_INGESTION_ENABLED=true`) or a fresh seed.
- **Alerts & Notifications:** The system seeds representative alerts (e.g., `STANDSTILL` events). Notifications are generated through `NotificationService` for the **existing** active ADMIN / TRAFFIC_CONTROLLER users. The seed creates no user accounts; create the first administrator with `python scripts/create_admin.py` (see `docs/deployment.md` §8) before seeding if you want notifications. Without recipients the seed still completes and reports that notifications were skipped.

## Real-Time Simulation vs History

**Important Distinction:**
The historical data populated during `python scripts/seed_demo.py` represents the past. 
When the backend application starts, if `TRAFFIC_INGESTION_ENABLED=true`, a background task utilizes the `SimulatedTrafficProvider` to continuously append *new* synthetic readings to the database in real-time. This provides the "live" updating effect seen on the frontend dashboard, without modifying or overwriting the historical deterministic baseline.

## Resetting the Dataset

The dataset is designed to be idempotent. You can drop the database tables and re-run migrations and the seed script at any time to restore the system to this exact baseline state.

```bash
cd backend
python scripts/seed_demo.py   # removes and re-creates the demo segments, cameras, routes and their data
```

> A full schema reset works: `alembic downgrade base` followed by `alembic upgrade head` (verified on PostgreSQL 16 after the AUDIT-013 fix). Then run `python scripts/create_admin.py ...` and `python scripts/seed_demo.py`.
