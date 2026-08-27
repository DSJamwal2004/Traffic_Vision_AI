# Real-Time Traffic Ingestion

Traffic Vision AI includes a modular background ingestion service capable of continuously fetching and recording traffic states.

## Architecture

The real-time ingestion layer sits cleanly inside the FastAPI backend and is entirely decoupled from the frontend clients.

```mermaid
flowchart TD
    Provider[TrafficProvider] --> Ingestion[TrafficIngestionService]
    Ingestion --> DB[(PostgreSQL)]
    Ingestion --> Alerts[Alert Evaluator]
```

### The `TrafficProvider` Abstraction

All data sources must implement the abstract `TrafficProvider` interface, exposing a single asynchronous method:
`get_current_readings()`

This abstraction ensures that the core application logic does not care whether data is coming from a live edge camera, an external REST API, or a local simulation.

### The `SimulatedTrafficProvider`

Currently, the default provider is the `SimulatedTrafficProvider`.
This class acts as a synthetic sensor array. On startup, it reads the latest known state from the database. On every tick, it applies a random-walk algorithm (modifying traffic volume by ±5% and adjusting speed dynamically based on the resulting density limit constraints). 

**Disclaimer:** The simulator is NOT a physical sensor feed. It is a mathematical model generating synthetic real-time telemetry.

### `TrafficIngestionService`

The ingestion service consumes the array of `TrafficReadingInput` objects provided by the `TrafficProvider`. 
1. **Persistence:** It efficiently batch-inserts the new `TrafficReading` records into PostgreSQL.
2. **Alert Debouncing:** It evaluates the readings against predefined thresholds. If a segment hits `STANDSTILL`, it creates an active `CRITICAL` alert. Once the segment recovers, it resolves the alert.

## Configuration

The ingestion loop is disabled by default for safety. It is controlled via standard environment variables:

- `TRAFFIC_INGESTION_ENABLED` (boolean): Master switch to run the lifespan background task.
- `TRAFFIC_PROVIDER` (string): Specifies the backend to use. Currently supports `"simulation"`.
- `TRAFFIC_SIMULATION_INTERVAL_SECONDS` (int): Delay between ingestion ticks (defaults to 15 seconds).

## Frontend Polling

The frontend React application does not maintain a WebSocket connection to the ingestion loop. Instead, the `Dashboard` and `Traffic Explorer` components leverage TanStack Query to intelligently poll the FastAPI REST endpoints (e.g., `/api/v1/segments/latest-reading` and `/api/v1/analytics/congestion-heatmap`) on an interval, allowing for highly cacheable and scalable read loads.

## Separation of Concerns (Predictions)

To prevent overwhelming the machine learning inference engine and exhausting computational resources, the real-time ingestion loop **does not** automatically trigger the ML forecast generation on every 15-second tick. Predictions are managed on a separate, lower-frequency path or requested on-demand via the Prediction Center.
