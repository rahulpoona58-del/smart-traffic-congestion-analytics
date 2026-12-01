# Smart Traffic Congestion Analytics Platform (TRAFFIC.AI)

A full-stack urban traffic monitoring and analytics platform combining a Flask REST + WebSocket backend, PostgreSQL telemetry storage, Redis rate-throttling (with database fallback), modular Python traffic-analysis pipelines, and a React + Tailwind CSS operations dashboard.

---

## Purpose

Urban traffic control centers need a unified interface to monitor intersection load, track anomalies, tune traffic signal phases, forecast near-term congestion, and generate audit reports. TRAFFIC.AI implements that end-to-end workflow with transparent separation between live model inference (YOLOv8 / PyTorch LSTM) and deterministic/diurnal simulation fallbacks when GPU weights or live RTSP camera feeds are unavailable.

---

## Features

- **Role-Based Authentication**: `bcrypt` password hashing and JWT session tokens (`Flask-JWT-Extended`) separating read/operational views (`operator`) from node management, model retraining, and audit exports (`owner`).
- **Executive Command Overview**: Real-time WebSocket (`Socket.IO`) and HTTP telemetry displaying congestion index, average network speed, bottlenecks, active alerts, camera stream health, historical corridor trend charts, and vehicle modal split composition.
- **Smart City Surveillance Map**: Interactive Leaflet/OpenStreetMap canvas plotting 50 Bangalore junction coordinates color-coded by congestion load (`green`, `amber`, `red`, `gray` offline) with zone filtering and an inspector side panel.
- **Live Camera Stream Analytics & Heatmaps**: Per-camera vehicle counts (`car`, `bike`, `bus`, `truck`, `rickshaw`), OpenCV Gaussian-blurred `COLORMAP_JET` thermal heatmaps, explicit `SIMULATION MODE` indicator when simulated, and live Webster-adapted signal phase countdowns.
- **Traffic Density & Signal Optimization**: Configurable Passenger Car Unit (PCU) congestion scoring (`low`, `medium`, `high`, `critical`) paired with Webster-adapted green-time, cycle-length, and delay-reduction calculations.
- **Congestion Forecasting**: Multi-horizon forecasts (`+15m`, `+30m`, `+60m`, `+1440m`) using either a normalized PyTorch LSTM trained with chronological 80/20 splitting or a clearly labeled `DiurnalCyclicalFallback` curve.
- **Incident Command Center**: Filterable alert history (`accident`, `wrong_side`, `stopped_vehicle`, `camera_offline`, `sudden_congestion`, `ambulance_detection`), severity triage, alert simulation trigger, and one-click resolution.
- **Automated Audit Exports**: On-demand ReportLab PDF audit reports and multi-sheet Excel (`.xlsx`) / CSV exports backed by PostgreSQL queries.

---

## Technology Stack

- **Backend**: Python 3.10+, Flask 3.0, Flask-SocketIO (threading async mode), Flask-JWT-Extended, Flask-CORS, bcrypt, ReportLab, Pandas, OpenPyXL
- **AI / Computer Vision / Analytics**: NumPy, OpenCV (`opencv-python-headless`), PyTorch (optional for LSTM training/inference), Ultralytics YOLOv8 (optional for live object tracking)
- **Database & Cache**: PostgreSQL 15 (`psycopg2-binary` `ThreadedConnectionPool`), Redis 7 (optional; automatic PostgreSQL timestamp throttling fallback when Redis is offline)
- **Frontend**: React 18, Vite 5, Tailwind CSS 3, Recharts, Axios, Socket.IO Client, Lucide Icons, Leaflet (OpenStreetMap tiles)
- **Testing & Containerization**: `pytest`, `verify_project.py`, Docker & Docker Compose

---

## Dataset & Data Source

No external proprietary city feed is bundled in the repository. Two reproducible PostgreSQL data sources are provided:

1. **Baseline Seed (`database/seed.sql`)**: Automatically applied on an empty database during startup. Seeds 5 Bangalore junction cameras, 24 hours of hourly traffic logs, sample alerts, and baseline prediction rows.
2. **Enterprise Generator (`backend/app/database_enterprise_seed.py`)**: Seeds 50 geolocated Bangalore intersections across 5 zones (`Central`, `North`, `South`, `East`, `West`) along with 12 months of diurnal/monsoon/weekend-adjusted traffic telemetry (~109,500 records) and historical alerts.

---

## Methodology

1. **Vehicle Detection & Classification**: `YOLODetector` runs `ultralytics` YOLOv8 tracking when `SIMULATION_MODE=False` and dependencies are present; otherwise it generates diurnal camera-profiled detections with persistent `track_id` values and clearly tags responses as simulated.
2. **PCU Density Scoring**: `TrafficDensityEngine` computes weighted Passenger Car Units (`car=1.0`, `bike=0.5`, `rickshaw=1.0`, `bus=3.0`, `truck=3.0`, configurable via environment variables) against junction capacity (`30.0` PCUs) and classifies congestion into `low` (<30%), `medium` (30–60%), `high` (60–80%), and `critical` (>=80%).
3. **Signal Timing Optimization**: `SmartSignalOptimizer` scales green phase duration between `15s` and `95s` based on current density and heavy-vehicle (`bus`/`truck`) priority boost, estimating phase split percentages and idle-delay reduction.
4. **Incident Detection**: `IncidentDetector` tracks consecutive bounding-box centroids for stationary vehicles, negative `dy` lane reversals for counter-flow movement, and rapid density spikes (`>= +25%` within 5 minutes).
5. **Forecasting**: `LSTMPredictor` normalizes density series to `[0, 1]`, splits chronologically (`80%` train / `20%` validation before windowing to avoid leakage), evaluates validation `MAE` and `RMSE`, persists model weights, and falls back to a double-Gaussian diurnal curve when `SIMULATION_MODE=True` or fewer than 12 historical points exist.

---

## Project Structure

```text
traffic/
├── ai_models/
│   ├── density_engine.py          # Configurable PCU density & congestion classifier
│   ├── heatmap_generator.py       # OpenCV JET thermal heatmap generator
│   ├── incident_detector.py       # Trajectory & rate-of-change incident tracker
│   ├── lstm_predictor.py          # PyTorch LSTM + DiurnalCyclicalFallback forecaster
│   ├── signal_optimizer.py        # Webster-adapted green-time & delay optimizer
│   └── yolo_detector.py           # YOLOv8 detector wrapper + diurnal simulator
├── backend/
│   ├── app/
│   │   ├── routes/                # analytics, assistant, cameras, predictions, reports
│   │   ├── __init__.py            # Flask app factory, /health, Socket.IO broadcaster
│   │   ├── auth.py                # JWT auth, bcrypt login, owner RBAC, user CRUD
│   │   ├── config.py              # Environment config & PCU weights
│   │   ├── database.py            # Threaded PG pool & schema/seed bootstrapper
│   │   └── database_enterprise_seed.py
│   ├── Dockerfile
│   ├── requirements.txt
│   └── run.py
├── database/
│   ├── schema.sql                 # PostgreSQL schema & indexes
│   └── seed.sql                   # Baseline schema-aligned seed data
├── frontend/
│   ├── src/
│   │   ├── context/AuthContext.jsx
│   │   ├── pages/                 # Overview, SurveillanceMap, CameraHealth, LiveAnalytics,
│   │   │                          # IncidentCommand, CameraManagement, Predictions, Reports, Settings, Login
│   │   └── App.jsx
│   ├── Dockerfile
│   └── package.json
├── tests/
│   ├── test_ai_modules.py         # Unit tests for AI/analytics & LSTM training/eval
│   ├── test_backend_api.py        # Flask API, JWT, RBAC & CRUD integration tests
│   └── test_sql_schema.py         # Schema vs seed consistency validation
├── .env.example
├── docker-compose.yml
└── verify_project.py              # End-to-end environment & API verification runner
```

---

## Setup Instructions

### Prerequisites

- Python 3.10+
- Node.js 18+ and npm
- PostgreSQL 15+ running locally (or Docker Desktop for containerized startup)
- Redis 7+ (optional locally; backend falls back to PostgreSQL throttling if Redis is unavailable)

### Environment Variables

Copy `.env.example` to `.env` in the project root and set your own credentials/secrets:

```bash
cp .env.example .env
```

Key variables:

| Variable | Description | Default |
| :--- | :--- | :--- |
| `SECRET_KEY` | Flask session secret key | Dev fallback (override in prod) |
| `JWT_SECRET_KEY` | JWT HS256 signing key (>= 32 chars) | Dev fallback (override in prod) |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://postgres:postgres@localhost:5432/traffic` |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `OWNER_EMAIL` | Bootstrap owner email | `owner@traffic.local` |
| `OWNER_PASSWORD` | Bootstrap owner password | `change-this-owner-password` |
| `SIMULATION_MODE` | `True` uses simulated detections/fallback forecasts | `True` |
| `VITE_API_URL` | Frontend API base URL | `http://localhost:5000` |

### Install Dependencies

```bash
pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
```

---

## How to Run It

### Option 1: Run Locally

1. Ensure PostgreSQL is running and reachable at `DATABASE_URL`.
2. (Optional) Populate the 50-camera, 12-month dataset:
   ```bash
   python backend/app/database_enterprise_seed.py
   ```
3. Start the Flask + Socket.IO API server:
   ```bash
   python -u backend/run.py
   ```
4. In a second terminal, start the Vite React client:
   ```bash
   cd frontend && npm run dev
   ```
5. Open `http://localhost:5173` and sign in with the `OWNER_EMAIL` and `OWNER_PASSWORD` configured in your `.env`.

### Option 2: Run with Docker Compose

```bash
docker compose up --build
```

- **Frontend**: `http://localhost:5173`
- **Backend `/health`**: `http://localhost:5000/health`

---

## Testing

Run the automated `pytest` suite (unit tests + live PostgreSQL API/RBAC integration tests):

```bash
python -m pytest -v
```

Run the full-stack diagnostic script (requires backend running on port `5000` and PostgreSQL running):

```bash
python verify_project.py
```

Build the frontend production bundle:

```bash
cd frontend && npm run build
```

---

## Results

- `python -m pytest -v -W error::UserWarning`: **13 passed** with zero warnings (AI detection/PCU/Webster/incident/heatmap/LSTM unit tests, SQL schema/seed validation, `/health`, JWT auth, RBAC enforcement, camera CRUD, analytics, forecasting, and CSV/Excel exports).
- `python verify_project.py` (with backend running against local PostgreSQL): **PROJECT STATUS: PASS** across Database, Redis fallback, Backend, Authentication, Vehicle Analytics, Forecasting, Signal Optimization, and Frontend Build.
- `npm run build` (Vite 5.4.21): compiled production bundle (`dist/`) with exit code `0`.

---

## Limitations

- **Simulation Mode Default**: Without live RTSP video streams and `ultralytics` YOLOv8 installed, vehicle counts and bounding boxes run in simulation mode (clearly badged in the UI and returned as `is_simulated: true`).
- **PyTorch Optional Dependency**: `torch` is commented out in `backend/requirements.txt` to keep container builds lightweight; when absent or when `SIMULATION_MODE=True`, forecasting uses `DiurnalCyclicalFallback`.
- **Single-Host Docker Verification**: `docker compose config` syntax validated cleanly, while container build/startup requires an active Docker Engine daemon on the host.
- **No Automated Video Upload Route**: Frame inference runs on simulated camera streams or direct Python calls to `YOLODetector.detect()`.

---

## Future Improvements

- Add an RTSP/video-file ingestion worker to process real camera feeds asynchronously via Celery/Redis queues.
- Integrate a dedicated camera/video upload UI endpoint for testing custom MP4 clips with `YOLODetector`.
- Add Alembic versioned migrations for production schema evolution.
- Add React component tests (Vitest / Playwright) alongside the Python `pytest` suite.
