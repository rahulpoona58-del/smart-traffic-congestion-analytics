import os
import sys
import time
import tempfile
import numpy as np

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from ai_models.yolo_detector import YOLODetector
from ai_models.density_engine import TrafficDensityEngine
from ai_models.signal_optimizer import SmartSignalOptimizer
from ai_models.incident_detector import IncidentDetector
from ai_models.heatmap_generator import HeatmapGenerator
from ai_models.lstm_predictor import LSTMPredictor, HAS_TORCH


def test_yolo_detector_simulation_counts_and_tracks():
    detector = YOLODetector(force_simulation=True)
    frame, counts, detections = detector.detect(None, camera_id=1)

    assert frame is not None
    assert set(counts.keys()) == {"car", "bike", "bus", "truck", "rickshaw"}
    assert sum(counts.values()) == len(detections)
    assert len(detections) >= 3
    for det in detections:
        assert "track_id" in det
        assert "box" in det and len(det["box"]) == 4


def test_yolo_detector_real_inference_when_available():
    from ai_models.yolo_detector import HAS_YOLO
    weights_path = os.path.join(REPO_ROOT, "ai_models", "weights", "yolov8n.pt")
    if not HAS_YOLO or not os.path.exists(weights_path):
        import pytest
        pytest.skip("ultralytics or yolov8n.pt not present locally")

    detector = YOLODetector(model_path=weights_path, force_simulation=False)
    assert detector.model is None  # Lazy loading: not loaded until detect() runs

    sample_frame = np.zeros((320, 480, 3), dtype=np.uint8)
    _, counts, detections = detector.detect(sample_frame, camera_id=1, use_tracker=False)
    assert detector.is_simulated is False
    assert detector.model is not None
    assert set(counts.keys()) == {"car", "bike", "bus", "truck", "rickshaw"}
    assert isinstance(detections, list)


def test_density_engine_pcu_calculation_and_classification():
    weights = {"car": 1.0, "bike": 0.5, "rickshaw": 1.0, "bus": 3.0, "truck": 3.0}
    engine = TrafficDensityEngine(pcu_weights=weights, default_capacity=30.0)

    low_res = engine.calculate_density({"car": 4, "bike": 2, "bus": 0, "truck": 0, "rickshaw": 1})
    assert low_res["pcu_total"] == 6.0
    assert low_res["density_score"] == 20.0
    assert low_res["congestion_level"] == "low"

    crit_res = engine.calculate_density({"car": 10, "bike": 10, "bus": 4, "truck": 2, "rickshaw": 2})
    assert crit_res["pcu_total"] == 35.0
    assert crit_res["density_score"] == 100.0
    assert crit_res["congestion_level"] == "critical"


def test_signal_optimizer_webster_bounds():
    optimizer = SmartSignalOptimizer(min_green=15, max_green=95, base_cycle=60)
    low_sig = optimizer.optimize_signal(15.0, {"car": 3, "bike": 2, "bus": 0, "truck": 0, "rickshaw": 1}, camera_id=1)
    assert 15 <= low_sig["recommended_green_seconds"] <= 95
    assert low_sig["recommended_action"] == "SKIP_EARLY"
    assert low_sig["delay_saved_percentage"] >= 5.0

    high_sig = optimizer.optimize_signal(90.0, {"car": 20, "bike": 20, "bus": 3, "truck": 2, "rickshaw": 5}, camera_id=2)
    assert high_sig["recommended_green_seconds"] >= low_sig["recommended_green_seconds"]
    assert high_sig["recommended_action"] == "EXTEND_MAX"


def test_incident_detector_stopped_wrong_side_and_congestion_spike():
    det = IncidentDetector(stopped_threshold_px=3.0, stopped_min_frames=3, wrong_side_dy_threshold=-15.0)

    # 1. Stopped vehicle over 3 frames (stationary box)
    stopped_box = [{"track_id": 10, "class": "car", "confidence": 0.9, "box": [100, 100, 160, 160]}]
    assert det.process_frame_data(1, 30.0, stopped_box) == []
    time.sleep(0.01)
    assert det.process_frame_data(1, 30.0, stopped_box) == []
    time.sleep(0.01)
    alerts = det.process_frame_data(1, 31.0, stopped_box)
    assert any(a["type"] == "stopped_vehicle" for a in alerts)

    # 2. Wrong-side upward motion & sudden congestion spike (+30%)
    det.process_frame_data(2, 20.0, [{"track_id": 99, "class": "bike", "confidence": 0.85, "box": [50, 200, 80, 230]}])
    time.sleep(0.01)
    alerts2 = det.process_frame_data(2, 50.0, [{"track_id": 99, "class": "bike", "confidence": 0.85, "box": [50, 150, 80, 180]}])
    types2 = {a["type"] for a in alerts2}
    assert "wrong_side" in types2
    assert "sudden_congestion" in types2


def test_heatmap_generator_outputs_valid_base64_jpeg():
    gen = HeatmapGenerator(width=320, height=240)
    uri = gen.generate([{"class": "car", "box": [40, 40, 100, 100]}])
    assert uri.startswith("data:image/jpeg;base64,")
    assert len(uri) > 100


def test_lstm_predictor_fallback_and_pytorch_training():
    # Fallback mode
    sim_pred = LSTMPredictor(force_simulation=True)
    res = sim_pred.predict([30.0] * 12, current_density=42.0, camera_id=1, time_horizon_mins=30)
    assert res["model_type"] == "DiurnalCyclicalFallback"
    assert 5.0 <= res["predicted_density"] <= 99.8

    # Insufficient real points forces fallback even when simulation=False
    if HAS_TORCH:
        with tempfile.TemporaryDirectory() as tmpdir:
            weights_file = os.path.join(tmpdir, "lstm_test.pt")
            real_pred = LSTMPredictor(force_simulation=False, weights_path=weights_file)
            short_res = real_pred.predict([30.0, 35.0], current_density=35.0, camera_id=1, time_horizon_mins=15)
            assert short_res["model_type"] == "DiurnalCyclicalFallback"

            # Train with synthetic diurnal wave (60 points -> chronological 80/20 split)
            series = [float(45 + 25 * np.sin(i / 4.0)) for i in range(60)]
            train_res = real_pred.train_pipeline(series, epochs=15)
            assert train_res["status"] == "success"
            assert train_res["model"] == "PyTorchLSTM"
            assert train_res["val_mae"] is not None
            assert train_res["val_rmse"] is not None
            assert os.path.exists(weights_file)

            lstm_out = real_pred.predict(series[-12:], current_density=series[-1], camera_id=1, time_horizon_mins=15)
            assert lstm_out["model_type"] == "PyTorchLSTM"
            assert 5.0 <= lstm_out["predicted_density"] <= 99.5
