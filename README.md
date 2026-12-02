# Smart Traffic Congestion Analytics Platform (TRAFFIC.AI)

A full-stack traffic surveillance analytics platform combining a Flask REST + Socket.IO backend, PostgreSQL telemetry persistence, Redis caching and throttling (with PostgreSQL fallback), modular Python CV/ML analytics (`YOLODetector`, PCU density scoring, `LSTMPredictor`, Webster signal timing, incident tracking, OpenCV thermal heatmaps), and a React + Tailwind CSS dashboard.

---

## Project Overview

Traffic operations teams need a single workspace to monitor corridor congestion, inspect active incidents, adjust intersection green-phase timings, forecast short-term load, and export audit reports. TRAFFIC.AI implements that end-to-end pipeline with strict separation between real model inference (YOLOv8 / PyTorch LSTM) and clearly labeled simulation/fallback modes when live RTSP feeds or optional GPU/model packages are absent.

---

## Architecture

- **Frontend (`frontend/`)**: React 18 + Vite 5 + Tailwind CSS 3 + Recharts + Leaflet (OpenStreetMap dark tiles) + Socket.IO client.
- **Backend API (`backend/`)**: Python Flask + Flask-SocketIO (`async_mode="threading"`) + Flask-JWT-Extended + `bcrypt` + ReportLab + OpenPyXL.
- **AI & Data Pipeline (`ai_models/`)**:
  - `YOLODetector`: Ultralytics YOLOv8 vehicle detection/tracking with lazy weight loading and diurnal Simulation Mode fallback.
  - `TrafficDensityEngine`: Configurable Passenger Car Unit (PCU) weighted density calculation and threshold classification.
  - `SmartSignalOptimizer`: Webster-adapted green-phase duration, cycle length, phase split, and delay reduction calculator.
  - `IncidentDetector`: Frame-to-frame centroid trajectory tracking (`stopped_vehicle`, `wrong_side`) and rapid density spike detection (`sudden_congestion`).
  - `HeatmapGenerator`: OpenCV Gaussian-blurred `COLORMAP_JET` thermal overlay encoded as base64 JPEG.
  - `LSTMPredictor`: Normalized PyTorch LSTM with chronological 80/20 train/validation split and `DiurnalCyclicalFallback`.
  - `data_validator.py`: Pandas schema/range validator, deduplicator, and PCU backfiller for external CSV traffic imports.
- **Storage & Caching**: PostgreSQL 15 (`ThreadedConnectionPool`) and Redis 7 (`RedisCacheManager` with automatic PostgreSQL fallback).

---

## Features

- **JWT Authentication & RBAC**: `bcrypt` password verification, HS256 JWT tokens, global `401` expiry logout, and `@role_required("owner")` access protection on admin/management routes.
- **Executive Command Overview**: Live WebSocket (`live_telemetry`) + HTTP KPIs, corridor congestion trend chart, vehicle modal split chart, active disruption alerts, and camera grid.
- **Smart City Surveillance Map**: Interactive Leaflet/OpenStreetMap canvas plotting geolocated cameras with zone filters and an inspector drawer.
- **Live Analytics & Media Analysis**: Per-camera live/simulated counts, OpenCV thermal heatmaps, explicit `SIMULATION MODE` indicator when simulated, signal phase countdowns, and `POST /api/analytics/analyze-media` for image/video uploads.
- **External CSV Ingestion**: `POST /api/analytics/import-csv` validates timestamps, camera IDs, non-negative counts, deduplicates `(camera_id, timestamp)` records, computes missing PCU metrics, and inserts into PostgreSQL.
- **Incident Command Center**: Filterable alert history, severity badges, simulation trigger, and one-click resolution.
- **Forecasting (`+15m`, `+30m`, `+60m`, `+1440m`)**: PyTorch LSTM or clearly tagged `DiurnalCyclicalFallback` forecasts with validation MAE/RMSE metrics during retraining.
- **PDF, Excel, & CSV Audits**: ReportLab PDF audit documents and multi-sheet `.xlsx` / `.csv` telemetry exports.

---

## Technology Stack

- **Backend**: Python 3.10+ (tested on 3.10 in Docker and 3.14 locally), Flask 3.0.2, Flask-SocketIO 5.6.1, Flask-JWT-Extended 4.6.0, Flask-Cors 4.0.0, bcrypt, psycopg2-binary, redis, ReportLab, Pandas, OpenPyXL
- **AI / CV**: NumPy, OpenCV (`opencv-python-headless` / `opencv-python`), PyTorch (optional), Ultralytics YOLOv8 (optional)
- **Frontend**: React 18, Vite 5, Tailwind CSS 3, Recharts, Axios, Socket.IO Client, Lucide Icons, Leaflet
- **Infrastructure & Testing**: PostgreSQL 15, Redis 7, Docker & Docker Compose, `pytest`

---

## Data Sources and Limitations

No proprietary municipal RTSP feed or paid external traffic API is bundled. Two local/reproducible data sources are included:

1. **Baseline Seed (`database/seed.sql`)**: Synthetic/seeded demonstration data applied automatically when `cameras` is empty (5 Bangalore intersections, 24 hourly buckets per active node, 4 alerts, 6 baseline predictions).
2. **Enterprise Seed (`backend/app/database_enterprise_seed.py`)**: Synthetic/seeded demonstration generator covering 50 Bangalore junction coordinates across 5 zones (`Central`, `North`, `South`, `East`, `West`) with 12 months of diurnal/weekend/monsoon-adjusted records.
3. **External CSV / Media Inputs**: Real traffic CSV datasets can be imported via `POST /api/analytics/import-csv`, and real images/video clips can be analyzed via `POST /api/analytics/analyze-media` or `YOLODetector.detect_video(...)`.

---

## Setup Instructions

### Prerequisites

- Python 3.10+ and Node.js 18+ (for local development), **or** Docker Desktop / Docker Engine with Docker Compose v2+.

### Environment Configuration

Copy `.env.example` to `.env` and set your own secrets and credentials:

```bash
cp .env.example .env
```

Key environment variables:

| Variable | Description | Default |
| :--- | :--- | :--- |
| `SECRET_KEY` | Flask session secret | Dev fallback (override in prod) |
| `JWT_SECRET_KEY` | HS256 JWT signing key (>= 32 chars) | Dev fallback (override in prod) |
| `CORS_ORIGINS` | Allowed frontend origins (comma-separated) | `http://localhost:5173,http://127.0.0.1:5173` |
| `DATABASE_URL` | PostgreSQL DSN | `postgresql://postgres:postgres@localhost:5432/traffic` |
| `REDIS_URL` | Redis DSN | `redis://localhost:6379/0` |
| `REDIS_CACHE_TTL` | Overview cache TTL in seconds | `5` |
| `OWNER_EMAIL` | Bootstrap owner email | `owner@traffic.local` |
| `OWNER_PASSWORD` | Bootstrap owner password | `change-this-owner-password` |
| `SIMULATION_MODE` | `True` uses simulated fallback; `False` runs YOLOv8/PyTorch | `True` |
| `YOLO_MODEL_PATH` | Path to `.pt` weights file | `ai_models/weights/yolov8n.pt` |
| `YOLO_CONFIDENCE` | YOLO detection confidence threshold | `0.25` |
| `YOLO_DEVICE` | `auto`, `cpu`, or `cuda` | `auto` |
| `VITE_API_URL` | Frontend Axios & Socket.IO target URL | `http://localhost:5000` |

---

## Local Run Instructions

### PostgreSQL and Redis Setup

- **PostgreSQL 15+**: Ensure PostgreSQL is listening on port `5432` (backend automatically creates the `traffic` database if permitted and runs `database/schema.sql` + `database/seed.sql`).
- **Redis 7+** (optional locally): Listen on port `6379`. If Redis is unavailable, `RedisCacheManager` gracefully falls back to direct PostgreSQL queries and 10-second SQL timestamp throttling.

### Start Backend & Frontend

```bash
pip install -r backend/requirements.txt
cd frontend && npm install && cd ..

# Optional: populate 50 cameras and 12 months of demonstration records
python backend/app/database_enterprise_seed.py

# Terminal 1: API & WebSocket server
python -u backend/run.py

# Terminal 2: React Vite client
cd frontend && npm run dev
```

Open `http://localhost:5173` and sign in using the `OWNER_EMAIL` and `OWNER_PASSWORD` configured in `.env`.

---

## Docker Run Instructions

Run the complete stack (PostgreSQL 15, Redis 7, Flask Backend, React Vite Frontend) with:

```bash
docker compose up -d --build
```

- **Frontend**: `http://localhost:5173`
- **Backend Health**: `http://localhost:5000/health`
- **Host Port Note**: Docker PostgreSQL maps `${POSTGRES_PORT:-5433}:5432` to avoid colliding with an existing local PostgreSQL instance on `5432`, while containers communicate internally over `db:5432` and `redis:6379`.
- **Persistence**: `docker compose down` followed by `docker compose up -d` preserves `pgdata`, `uploads`, and `reports` volumes.

---

## YOLO Model Setup & Simulation Mode

1. **Simulation Mode (`SIMULATION_MODE=True`, default)**: Runs without downloading PyTorch or Ultralytics weights. Live analytics returns `is_simulated: true` and renders a `SIMULATION MODE` badge in the UI.
2. **Real YOLOv8 Inference (`SIMULATION_MODE=False`)**:
   - Install `ultralytics` and `torch` (`pip install ultralytics torch`).
   - On the first real detection call, `YOLODetector` lazily loads `YOLO_MODEL_PATH` (`ai_models/weights/yolov8n.pt`, downloaded automatically from Ultralytics official release if absent; ignored by `.gitignore`).
   - Supported COCO vehicle classes: `car` (2), `motorcycle` mapped to `bike` (3), `bus` (5), `truck` (7).
   - If weights, GPU, or `ultralytics` are unavailable at runtime, `YOLODetector` logs a warning and falls back to Simulation Mode without crashing.

---

## Tests

Run the full automated suite (`pytest`):

```bash
python -m pytest -v
```

Run the end-to-end stack verification script (with backend running on port `5000`):

```bash
python verify_project.py
```

Build the frontend production bundle:

```bash
cd frontend && npm run build
```

---

## Troubleshooting

- **Port `5432` Already in Use**: Docker Compose defaults to host port `5433` for `traffic_db`. If connecting host tools to Docker PG, set `DATABASE_URL=postgresql://postgres:postgres@localhost:5433/traffic`.
- **Redis Offline Locally**: `/health` reports `"redis": "offline (...)"` while `"status"` remains `"healthy"`; analytics continue working using PostgreSQL fallback throttling.
- **Docker Build Slow Context Transfer**: `.dockerignore` and `frontend/.dockerignore` exclude `node_modules/`, `dist/`, `.git/`, and `*.pt` weights.

---

## Limitations

- Real YOLOv8 inference requires `ultralytics` + `torch` (excluded from `backend/requirements.txt` by default so Docker builds stay lightweight).
- Seeded Bangalore datasets represent synthetic demonstration telemetry rather than live municipal sensor feeds.
- Live RTSP camera streams require network-accessible camera endpoints configured in `cameras.stream_url` or uploaded media via `/api/analytics/analyze-media`.

---

## Future Improvements

- Add an asynchronous background worker (Celery/RQ) for continuous RTSP stream ingestion.
- Add UI controls on Live Analytics for uploading sample MP4/image clips directly to `/api/analytics/analyze-media` and CSV files to `/api/analytics/import-csv`.
- Add Alembic database migrations and frontend Vitest/Playwright component tests.
