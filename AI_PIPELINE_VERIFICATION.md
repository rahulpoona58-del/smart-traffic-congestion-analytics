# AI/Analytics Pipeline Verification: TRAFFIC.AI

This document outlines the test methodology, validation commands, and verified behaviors for the AI and analytics pipeline.

---

## Verification Commands

Run the unit and integration tests for all AI modules:

```bash
python -m pytest tests/test_ai_modules.py -v
```

Run the full project verification script:

```bash
python verify_project.py
```

---

## Pipeline Validation Summary

### 1. YOLO Vehicle Detection & Counting (`ai_models/yolo_detector.py`)
- Uses `ultralytics` YOLOv8 tracking when `SIMULATION_MODE=False` and `ultralytics` is installed.
- Falls back to deterministic-RNG diurnal simulation mode when `SIMULATION_MODE=True` or dependencies are absent, generating `track_id`, bounding boxes, and counts for `car`, `bike`, `bus`, `truck`, `rickshaw`.

### 2. PCU Density Engine (`ai_models/density_engine.py`)
- Reads configurable PCU weights from `Config.PCU_WEIGHTS` (`car=1.0`, `bike=0.5`, `rickshaw=1.0`, `bus=3.0`, `truck=3.0`).
- Maps computed density percentages into `low` (<30%), `medium` (30-60%), `high` (60-80%), and `critical` (>=80%).

### 3. Smart Signal Optimization (`ai_models/signal_optimizer.py`)
- Computes recommended green duration (`15s`–`95s`), phase cycle length, phase split percentage, and estimated delay reduction percentage using PCU demand and heavy-vehicle priority weighting.

### 4. Incident Detection (`ai_models/incident_detector.py`)
- Tracks per-camera vehicle centroid trajectories across frames for stationary vehicles (`stopped_vehicle`) and counter-flow `dy` reversals (`wrong_side`).
- Flags rapid congestion rate-of-change spikes (`>= +25%` density jump within 5 minutes).

### 5. Heatmap Generation (`ai_models/heatmap_generator.py`)
- Accumulates vehicle detections into a spatial density grid, applies Gaussian smoothing and `cv2.COLORMAP_JET`, and returns a valid base64 JPEG data URI.

### 6. LSTM Forecasting (`ai_models/lstm_predictor.py`)
- Normalizes inputs to `[0, 1]`, splits chronologically (`80%` train / `20%` validation before sequence windowing to avoid temporal leakage), computes validation MAE & RMSE, and persists weights when `PyTorchLSTM` trains.
- Explicitly switches to and labels `DiurnalCyclicalFallback` when `SIMULATION_MODE=True` or when fewer than 12 historical data points are available.
