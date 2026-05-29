# Smart Traffic Congestion Analytics Platform (TRAFFIC.AI)

TRAFFIC.AI is an enterprise-grade, microservice-ready Smart Traffic Congestion Analytics Platform. The system utilizes real-time vehicle detection (YOLOv8 / Simulated), Passenger Car Unit (PCU) congestion indexing, LSTM density forecasting, Webster-based traffic light cycle timing optimization, and spatial OpenCV heatmaps to coordinate smart junctions.

---

## 🚦 Features & AI Modules

1. **YOLOv8 Vehicle Detection**: Detects, annotates, and counts cars, bikes, buses, commercial trucks, and auto-rickshaws.
2. **Weighted Traffic Density Engine**: Translates raw vehicle counts into high-fidelity congestion levels (`low`, `medium`, `high`, `critical`) using custom Passenger Car Unit (PCU) multipliers.
3. **LSTM Forecast Engine**: Autoregressive neural forecasting at +15m, +30m, and +60m horizons. Toggles to a diurnal double-Gaussian model when sparse.
4. **Smart Signal Optimization**: Implements Webster's delay equation to dynamically adjust green light phases and compute idle-delay reduction indices.
5. **Surveillance Incident Detection**: Flags safety disruptions including stopped vehicles (breakdowns), wrong-side driving, and sudden rate-of-change spikes.
6. **OpenCV Heatmap Generator**: Compiles 2D coordinate splats, applies Gaussian blurs, overlays JET thermal profiles, and yields base64 web assets.
7. **PDF Performance Audits**: Compiles Letter-sized summaries detailing bottleneck frequencies, active incidents, and vehicle composition charts using ReportLab.

---

## 🏗️ Microservices Architecture

* **Database**: PostgreSQL 15 (Stores user records, cameras, logs, forecasts, alerts, and PDF files).
* **Cache**: Redis 7 (Implements API log throttling, preventing DB floods).
* **Backend REST API**: Python Flask + psycopg2 connection pooling + Flask JWT authentication.
* **Frontend client**: React + Tailwind CSS v3 + Recharts + Lucide Icons (Sleek dark glassmorphic dashboard design).
* **Orchestration**: Docker Compose.

---

## 🚀 Setup & Launch (One Command)

The entire platform is fully containerized. Initialize and start all components with a single command from your terminal:

```bash
docker-compose up --build
```

Once the container initialization is completed, access the applications at:
* **React Frontend Dashboard**: [http://localhost:5173](http://localhost:5173)
* **Flask REST API (Health Check)**: [http://localhost:5000/health](http://localhost:5000/health)

---

## 🔐 Credentials & Access Control

The database is automatically pre-seeded with tables, historical timelines, cameras, and two testing user profiles:

| Profile Role | Email Address | Password | Privileges |
| :--- | :--- | :--- | :--- |
| **System Administrator** | `admin@traffic.control` | `admin123` | Full CRUD operations, Camera Registry configuration |
| **Traffic Operator** | `operator@traffic.control` | `operator123` | Read-only feeds, telemetry metrics, PDF generation |

---

## 📂 Core Folder Structure

```
traffic/
├── backend/               # Python Flask API Microservice
│   ├── app/
│   │   ├── routes/        # auth, cameras, analytics, predictions, reports blueprints
│   │   ├── config.py      # Environment variables configuration
│   │   ├── database.py    # PG Pool and self-healing migrations runner
│   │   └── auth.py        # JWT auth and RBAC decorators
│   ├── requirements.txt   # Pip package dependencies
│   ├── run.py             # Server starting script
│   └── Dockerfile         # Python slim containerization
├── frontend/              # React Vite client
│   ├── src/
│   │   ├── context/       # AuthContext and Axios interceptors
│   │   ├── pages/         # Login, Overview, Live, Cameras, Predictions, Reports, Settings
│   │   ├── App.jsx        # Routing and Sidebar layout
│   │   ├── index.css      # Tailwind base and custom scrollbars
│   │   └── main.jsx       # Mounting react entry
│   ├── package.json       # Node package dependencies
│   ├── tailwind.config.js # Tailwind CSS custom configuration
│   ├── Dockerfile         # Node alpine containerization
│   └── vite.config.js     # Dev server port mapping
├── ai_models/             # Shared AI Processing modules
│   ├── yolo_detector.py   # YOLOv8 wrappers and mock fallbacks
│   ├── density_engine.py  # PCU-based density classifiers
│   ├── lstm_predictor.py  # LSTM forecasting networks
│   ├── heatmap_generator.py # OpenCV base64 heatmaps generator
│   ├── signal_optimizer.py # Webster light durations optimizer
│   └── incident_detector.py # Trajectory anomaly trackers
├── database/              # PostgreSQL SQL schema and seeds
│   ├── schema.sql         # SQL table setups
│   └── seed.sql           # 24h historical records, cameras, alerts seed
├── docker-compose.yml     # Master Docker orchestration configuration
└── README.md              # Documentation manual
```

---

## 🛠️ Verification Checklist

1. **Docker Compose Boot**: All containers (`traffic_db`, `traffic_redis`, `traffic_backend`, `traffic_frontend`) should display green "Healthy" indicators in VS Code Docker panels.
2. **Schema & Seed Check**: Database tables are created on backend startup and preloaded with 24 hours of logs.
3. **Login validation**: Operator/Admin credentials trigger successful JWT handshakes.
4. **Live Surveillance Canvas**: Inspecting CAM-01 plots moving vehicle trackers and overlaying OpenCV-JET base64 heatmaps.
5. **Signal Timing**: Webster computations adjust light timers in real-time.
6. **LSTM Forecasting**: Composed charts map future bottlenecks.
7. **PDF Exporter**: Clicking "Compile Audit PDF" outputs fully styled documents to disk and launches instant downloads in browser.
