# Smart Traffic Congestion Analytics Platform (TRAFFIC.AI)

TRAFFIC.AI is an enterprise-grade, microservice-ready Smart Traffic Congestion Analytics Platform. The system utilizes vehicle detection (YOLOv8 / Simulated Fallback), Passenger Car Unit (PCU) congestion indexing, LSTM density forecasting, Webster-based traffic light cycle timing optimization, and spatial OpenCV heatmaps to coordinate smart junctions.

---

## 🏗️ Architecture

The platform operates as a multi-tier microservice architecture:
- **Database Layer**: PostgreSQL 15 (Stores system registry, historical traffic logs, camera parameters, prediction trends, incidents, and PDF exports index).
- **Caching Layer**: Redis 7 (Throttles database traffic logging rates and stores temporary session flags).
- **Backend API**: Python Flask serving REST routes and Socket.IO WebSocket broadcasts. Handles database pooling via psycopg2, encryption via bcrypt, JWT tokens via Flask-JWT-Extended, and ReportLab PDF document compilation.
- **AI Analytics Layer**: Modular Python processors (YOLOv8, PCU density engine, PyTorch LSTM predictor, OpenCV JET heatmap generator, Webster timing optimizer, and trajectory incident anomaly trackers).
- **Frontend Client**: React Single Page Application utilizing Vite, Tailwind CSS, Axios defaults, Recharts vector plotting, and Leaflet OpenStreetMap pins.

---

## 🚦 Features

1. **YOLO Vehicle Detection (Simulated Fallback)**: Detects and counts cars, motorcycles/bikes, buses, commercial trucks, and auto-rickshaws. Falls back to a diurnal hour model if OpenCV libraries are missing or weights cannot run.
2. **Passenger Car Unit (PCU) Density Engine**: Dynamically calculates traffic density based on configurable PCU multipliers.
3. **Congestion Classification**: Maps scores into `LOW`, `MEDIUM`, `HIGH`, or `CRITICAL` levels based on density thresholds.
4. **LSTM Autoregressive Forecasting**: Generates traffic density forecasts for +15m, +30m, +60m, and +1440m horizons. Dynamically flags and falls back to a diurnal double-Gaussian model if historical data points are sparse.
5. **Webster Traffic Signal Optimization**: Evaluates traffic volume, saturation flow, and density levels to recommend optimal green times, cycle lengths, and estimated delay savings.
6. **Incident Telemetry Tracking**: Automatically detects stopped vehicles (breakdowns), directional wrong-side driving, and sudden velocity rate changes.
7. **OpenCV JET Thermal Heatmaps**: Injects JET thermal colormaps to output base64 data URIs.
8. **Automated PDF & Excel Exporters**: Generates professional PDF audit reports and Excel sheets with Openpyxl.

---

## ⚙️ Environment Variables

A template file is available at `.env.example`. Create a `.env` file in the project root:

```bash
# Security
SECRET_KEY=super-secret-traffic-key-change-in-prod
JWT_SECRET_KEY=jwt-secret-key-traffic-token

# Connectivity (Use 'localhost' for local running, 'db'/'redis' for Docker)
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/traffic
REDIS_URL=redis://localhost:6379/0

# Default Credentials
OWNER_EMAIL=rahulpoona58@gmail.com
OWNER_PASSWORD=Rahul@123

# AI Parameters
SIMULATION_MODE=True
VITE_API_URL=http://localhost:5000
```

---

## 📦 Installation

Ensure Python 3.10+ and Node.js 18+ are installed.

1. **Clone the repository** and navigate to the directory.
2. **Install Backend Dependencies**:
   ```bash
   cd backend
   pip install -r requirements.txt
   cd ..
   ```
3. **Install Frontend Dependencies**:
   ```bash
   cd frontend
   npm install
   cd ..
   ```

---

## 💻 Run Locally

### 1. Boot Storage Layers
Ensure PostgreSQL is running locally on port 5432 and contains a database named `traffic` (or default credentials that allow the schema compiler to create it).

### 2. Start the Backend API
```bash
py -u backend/run.py
```
*Backend initializes connection pools, runs migrations, seeds 50 cameras with 100k+ historical rows, and listens on `http://localhost:5000`.*

### 3. Start the Frontend Dev Server
```bash
cd frontend
npm run dev
```
*Frontend client mounts components on `http://localhost:5173`.*

---

## 🐳 Run with Docker

The entire platform is fully containerized. Initialize and build all services with:

```bash
docker compose up --build
```
- PostgreSQL healthcheck runs database checks.
- Redis healthcheck verifies CLI ping.
- Backend runs on `http://localhost:5000` after storage layers are healthy.
- Frontend mounts on `http://localhost:5173` after backend health check passes.

---

## 🧪 Testing & Verification

Run the automated verification suite to execute tests for database connection, Redis, auth JWT, AI algorithms, and frontend build:

```bash
py verify_project.py
```

---

## 📋 Demo Workflow

1. Open `http://localhost:5173` in a web browser.
2. Log in using owner credentials:
   - **Email**: `rahulpoona58@gmail.com`
   - **Password**: `Rahul@123`
3. **Overview Dashboard**: Renders overall KPI counts, active alarms, and historical hourly graphs. Real-time updates ticker via WebSocket broadcasts.
4. **Live stream workstation**: View individual CAM-01 counts, stream overlays, and Webster signal timer countdowns.
5. **Surveillance Map**: View the Leaflet OpenStreetMap displaying geolocated camera pins. Click a pin to load splits, speeds, and ping health stats.
6. **Incident Command**: Check real-time alarms. Click "Simulate Alert" to broadcast events, filter types, or resolve incidents.
7. **PDF Exporter**: Navigate to PDF reports tab, click "Compile Audit PDF" to generate and download reports.

---

## ⚠️ Known Limitations

- **YOLOv8 Execution**: In environments lacking CUDA GPUs or without `ultralytics` installed, the detector runs in Simulation Mode, generating simulated bounding box frames.
- **LSTM Forecasting**: Neural autoregressive forecasting falls back to cyclical diurnal expectation equations if sequence lengths are shorter than 12 interval samples.
- **Redis Connection**: If Redis is offline, the backend falls back to logging rate throttles inside PostgreSQL tables.
- **Docker Compose**: Requires the Docker engine to be installed and active on the host OS.
