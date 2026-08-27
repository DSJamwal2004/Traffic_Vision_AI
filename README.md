# Traffic Vision AI

> **Smart Traffic Prediction & Congestion Management System**

![Traffic Vision AI Banner](https://img.shields.io/badge/Traffic_Vision-AI-blue?style=for-the-badge) 
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=flat-square&logo=typescript)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?style=flat-square&logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=flat-square&logo=postgresql)

Traffic Vision AI is an end-to-end smart city platform designed to monitor traffic conditions, analyze historical trends, generate machine-learning-powered forecasts, and manage operational alerts across a geographic corridor.

This repository represents the full-stack implementation, including the FastAPI backend, React/Vite frontend, deterministic data generation, and real-time simulation layer.

## 🌟 Product Workflow

```mermaid
flowchart TD
    A[Simulated Traffic Data] -->|Real-Time Ingestion| B[Traffic State]
    B --> C[Analytics Engine]
    B --> D[ML Forecasting]
    B --> E[Operational Alerts]
    D --> F[Route Intelligence]
    C --> G[AI Reports & Decisions]
    E --> G
    F --> G
```

## ✨ Key Features

- **Dashboard:** High-level system overview including current KPI metrics, active alerts, and recent AI reports.
- **Traffic Explorer:** Interactive MapLibre geographic visualization of all 21 road segments, real-time congestion heatmaps, and individual segment history.
- **Prediction Center:** Advanced ML forecasting. View expected traffic states across 15, 30, and 60-minute horizons based on the backend ML models.
- **Route Intelligence:** Compare multi-segment routes to calculate estimated travel times and discover the fastest path.
- **Alerts & Incidents:** Automated backend event debouncing. Generates critical alerts when segments reach STANDSTILL, notifying administrators.
- **Analytics & Reporting:** Aggregated historical metrics, peak-hour identification, and AI-summarized insights.
- **Administration & RBAC:** Complete infrastructure management (Cameras, Segments, Routes) gated behind JWT-based Role-Based Access Control (`ADMIN`, `TRAFFIC_CONTROLLER`, `PUBLIC_USER`).
- **Real-Time Traffic Simulation:** Continuous background daemon that evolves traffic states dynamically to drive the frontend applications during development and demos.

## 🏗 System Architecture

```mermaid
flowchart LR
    subgraph Frontend [React SPA]
        UI[Components] --> TQ[TanStack Query]
        TQ --> API[API Client]
        Map[MapLibre]
    end

    subgraph Backend [FastAPI]
        Router[API Routers] --> Service[Business Logic]
        Service --> ML[Prediction Engine]
        Service --> DB[(PostgreSQL)]
    end

    API <-->|REST| Router
```

### Real-Time Ingestion Architecture

A critical component of this project is the real-time simulation layer that continuously pushes new readings into the database, powering the frontend's dashboard and maps.

```mermaid
flowchart TD
    Sim[Simulated Traffic Provider] -->|Ticks| Ingest[Traffic Ingestion Service]
    Ingest -->|Inserts| DB[(PostgreSQL)]
    DB -->|Polled by| API[FastAPI]
    API -->|TanStack Query| UI[Frontend Dashboard / Map]
```
*(Note: ML Predictions are intentionally decoupled from the raw 15-second simulation ticks to prevent overwhelming the ML inference pipeline.)*

## 📊 Data Provenance & The Demo Dataset

The system is seeded with a highly realistic, yet explicitly **simulated** dataset representing a major road corridor in Pune, India.

- **Geographic Context:** REAL (Pune corridor coordinates, 11 cameras, 21 segments, 7 routes).
- **Traffic History:** SYNTHETIC (Over 40,000 deterministic historical readings seeded to represent diurnal patterns, rush hours, and anomalies).
- **Live Traffic:** SIMULATED (The backend continuously runs a random-walk simulation algorithm to mimic evolving traffic flow).
- **Predictions & Alerts:** GENERATED (The backend actively analyzes the synthetic traffic and generates real alerts and ML predictions).

See [docs/demo-data.md](docs/demo-data.md) for a detailed breakdown of the seed data.
See [backend/docs/realtime-traffic.md](backend/docs/realtime-traffic.md) for details on the simulation mechanics.

## 📂 Repository Structure

```
Traffic_Vision_AI/
├── backend/            # FastAPI server, Python services, Pytest suite (384 tests)
│   ├── app/            # Main application code (Routers, Models, Services)
│   ├── docs/           # Backend-specific architecture and API documentation
│   └── tests/          # Pytest suite
├── frontend/           # React 19 + Vite + Tailwind 4 frontend application (62 tests)
│   ├── src/            # Components, Pages, TanStack Query hooks, MapLibre UI
│   └── docs/           # Frontend specific documentation (if any)
├── ml/                 # Machine Learning model training scripts and Jupyter notebooks
├── docs/               # Global project documentation
└── README.md
```

## 🚀 Getting Started

### Prerequisites
- Node.js (v20+)
- Python (v3.11+)
- PostgreSQL (v16+)
- `uv` Python package manager (recommended)

### 1. Database Setup
Ensure PostgreSQL is running and create a database named `trafficvision`:
```sql
CREATE DATABASE trafficvision;
```

### 2. Backend Setup
```bash
cd backend
# Create environment
uv venv
# Install dependencies
uv pip install -r pyproject.toml
# Run migrations and seed the database
python -m alembic upgrade head
python seed.py
```

Create a `.env` file in the `backend` directory (copy from `.env.example` if available) and ensure `DATABASE_URL` and `JWT_SECRET_KEY` are set.
Enable the real-time simulation in your `.env`:
```env
TRAFFIC_INGESTION_ENABLED=true
TRAFFIC_PROVIDER=simulation
TRAFFIC_SIMULATION_INTERVAL_SECONDS=15
```

Start the backend:
```bash
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
The frontend will start at `http://localhost:4173` (or 5173).

## 🧪 Testing

Both environments include comprehensive test suites.

**Backend (384 tests):**
```bash
cd backend
uv run pytest tests/
```

**Frontend (62 tests):**
```bash
cd frontend
npm run test -- --run
npx tsc --noEmit
```

## 🚢 Deployment Considerations

- **Frontend:** Built as a static SPA (`npm run build`). Host on Vercel, Netlify, or standard Nginx/Apache. Must configure a catch-all route redirecting to `index.html` for client-side routing.
- **Backend:** standard ASGI application. Deploy via Uvicorn/Gunicorn on Render, AWS ECS, Heroku, or a VPS.
- **Database:** Managed PostgreSQL instance (e.g., AWS RDS, Supabase, Neon).
- **Environment:** The real-time simulation should generally be **disabled** in a production environment unless specifically required for a live demo deployment, as it writes continuously to the database.

## 🚧 Limitations

- **Simulated Traffic:** The system does not currently pull from live physical sensors or external APIs (e.g., Google Maps API). All real-time data is driven by the internal deterministic `SimulatedTrafficProvider`.
- **Navigation:** The MapLibre visualization renders segment traffic states and route polylines but does not provide turn-by-turn user navigation.
- **Polling:** The frontend currently utilizes TanStack Query polling (HTTP REST) to fetch real-time updates. WebSocket streaming is not yet implemented.

## 🔮 Future Work

- Integration with external live traffic APIs (e.g., TomTom, HERE).
- WebSocket (or Server-Sent Events) streaming for lower-latency dashboard updates.
- Physical camera/sensor edge-device ingestion endpoints.
- Expanded geographic coverage beyond the initial Pune corridor.
