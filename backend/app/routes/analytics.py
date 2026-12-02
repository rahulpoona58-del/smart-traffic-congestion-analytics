import logging
import os
import random
import time
import pandas as pd
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from psycopg2.extras import execute_values
from werkzeug.utils import secure_filename

from app.auth import role_required
from app.cache import cache
from app.config import Config
from app.database import db

from ai_models.data_validator import validate_and_clean_traffic_df
from ai_models.density_engine import TrafficDensityEngine
from ai_models.heatmap_generator import HeatmapGenerator
from ai_models.incident_detector import IncidentDetector
from ai_models.signal_optimizer import SmartSignalOptimizer
from ai_models.yolo_detector import YOLODetector

logger = logging.getLogger("traffic.analytics")
analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")

# Instantiate AI modules
detector = YOLODetector(force_simulation=Config.SIMULATION_MODE)
density_engine = TrafficDensityEngine()
signal_optimizer = SmartSignalOptimizer()
heatmap_gen = HeatmapGenerator()
incident_detector = IncidentDetector()

OVERVIEW_CACHE_KEY = "traffic:overview_stats"
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
ALLOWED_VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv"}


def _should_log_traffic(camera_id):
    """Checks 10-second logging throttle via Redis, falling back to PostgreSQL timestamp check."""
    acquired = cache.acquire_throttle(f"traffic_log_throttle:{camera_id}", ttl=10)
    if acquired is not None:
        return acquired

    last_log = db.execute_query(
        "SELECT timestamp FROM traffic_data WHERE camera_id = %s ORDER BY timestamp DESC LIMIT 1",
        (camera_id,),
        fetch=True,
    )
    return not last_log or (time.time() - last_log[0][0].timestamp()) > 10.0


@analytics_bp.route("/overview-stats", methods=["GET"])
@jwt_required()
def overview_stats():
    cached = cache.get_json(OVERVIEW_CACHE_KEY)
    if cached is not None:
        cached["cache_hit"] = True
        return jsonify(cached), 200

    cam_rows = db.execute_query(
        "SELECT COUNT(*), COUNT(*) FILTER (WHERE status = 'active'), "
        "COALESCE(AVG(uptime) FILTER (WHERE status = 'active'), 0) FROM cameras",
        fetch=True,
    )
    total_cams, active_cams, avg_uptime = cam_rows[0] if cam_rows else (0, 0, 0.0)

    density_query = """
        WITH latest_records AS (
            SELECT DISTINCT ON (camera_id) camera_id, congestion_score, average_speed, incident_flag
            FROM traffic_data
            ORDER BY camera_id, timestamp DESC
        )
        SELECT AVG(congestion_score),
               COUNT(*) FILTER (WHERE congestion_score > 60.0),
               AVG(average_speed)
        FROM latest_records
        JOIN cameras ON latest_records.camera_id = cameras.id
        WHERE cameras.status = 'active'
    """
    dens_rows = db.execute_query(density_query, fetch=True)
    avg_density, congestion_bottlenecks, avg_speed = dens_rows[0] if dens_rows else (0.0, 0, 0.0)

    alert_rows = db.execute_query("SELECT COUNT(*) FROM alerts WHERE status = 'active'", fetch=True)
    active_alerts = alert_rows[0][0] if alert_rows else 0

    vehicle_rows = db.execute_query(
        "SELECT COALESCE(SUM(vehicle_count), 0) FROM traffic_data WHERE timestamp >= NOW() - INTERVAL '24 hours'",
        fetch=True,
    )
    vehicles_processed = vehicle_rows[0][0] if vehicle_rows else 0

    payload = {
        "total_cameras": int(total_cams or 0),
        "active_cameras": int(active_cams or 0),
        "camera_uptime": round(float(avg_uptime or 0.0), 2),
        "average_density": round(float(avg_density or 0.0), 2),
        "congestion_bottlenecks": int(congestion_bottlenecks or 0),
        "active_alerts": int(active_alerts or 0),
        "vehicles_processed_24h": int(vehicles_processed or 0),
        "average_speed": round(float(avg_speed or 0.0), 1),
        "is_simulated": detector.is_simulated,
        "cache_hit": False,
    }
    cache.set_json(OVERVIEW_CACHE_KEY, payload, ttl=Config.REDIS_CACHE_TTL)
    return jsonify(payload), 200


@analytics_bp.route("/live/<int:camera_id>", methods=["GET"])
@jwt_required()
def live_analytics(camera_id):
    cam_rows = db.execute_query(
        "SELECT id, name, status FROM cameras WHERE id = %s", (camera_id,), fetch=True
    )
    if not cam_rows:
        return jsonify({"msg": "Camera not found"}), 404

    _, cam_name, _ = cam_rows[0]

    _, counts, detections = detector.detect(None, camera_id=camera_id)

    density_info = density_engine.calculate_density(counts)
    density_score = density_info["density_score"]
    congestion_level = density_info["congestion_level"]
    total_vehicles = density_info["total_vehicles"]

    average_speed = max(5.0, 65.0 - (density_score * 0.5))
    incident_flag = False
    if density_score > 85.0:
        incident_flag = True
        average_speed = max(3.0, average_speed * 0.4)

    heatmap_b64 = heatmap_gen.generate(detections)
    signal_recommendation = signal_optimizer.optimize_signal(density_score, counts, camera_id)

    new_incidents = incident_detector.process_frame_data(camera_id, density_score, detections)
    for inc in new_incidents:
        dup_query = (
            "SELECT id FROM alerts WHERE camera_id = %s AND type = %s "
            "AND status = 'active' AND timestamp >= NOW() - INTERVAL '5 minutes'"
        )
        if not db.execute_query(dup_query, (camera_id, inc["type"]), fetch=True):
            db.execute_non_query(
                "INSERT INTO alerts (camera_id, type, description, severity, status) VALUES (%s, %s, %s, %s, 'active')",
                (camera_id, inc["type"], inc["description"], inc["severity"]),
            )
            cache.delete(OVERVIEW_CACHE_KEY)

    if _should_log_traffic(camera_id):
        db.execute_non_query(
            """
            INSERT INTO traffic_data (
                camera_id, vehicle_count, car_count, bike_count, bus_count, truck_count,
                auto_rickshaw_count, congestion_score, average_speed, incident_flag
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                camera_id,
                total_vehicles,
                counts["car"],
                counts["bike"],
                counts["bus"],
                counts["truck"],
                counts["rickshaw"],
                density_score,
                average_speed,
                incident_flag,
            ),
        )

    alert_rows = db.execute_query(
        "SELECT id, type, description, severity, timestamp FROM alerts "
        "WHERE camera_id = %s AND status = 'active' ORDER BY timestamp DESC",
        (camera_id,),
        fetch=True,
    )
    alerts_list = [
        {
            "id": ar[0],
            "type": ar[1],
            "description": ar[2],
            "severity": ar[3],
            "timestamp": ar[4].isoformat() if ar[4] else None,
        }
        for ar in alert_rows
    ]

    return jsonify({
        "camera_id": camera_id,
        "camera_name": cam_name,
        "density_score": density_score,
        "congestion_level": congestion_level,
        "vehicle_counts": counts,
        "total_vehicles": total_vehicles,
        "heatmap": heatmap_b64,
        "signal_recommendation": signal_recommendation,
        "active_alerts": alerts_list,
        "average_speed": round(average_speed, 1),
        "incident_flag": incident_flag,
        "is_simulated": detector.is_simulated,
    }), 200


@analytics_bp.route("/analyze-media", methods=["POST"])
@jwt_required()
def analyze_media():
    """
    Analyzes an uploaded image or video clip via YOLODetector (or simulation fallback),
    calculates PCU congestion metrics, signal timing, and generates a spatial heatmap.
    """
    if "file" not in request.files:
        return jsonify({"msg": "No media file uploaded"}), 400

    upload = request.files["file"]
    if not upload or not upload.filename:
        return jsonify({"msg": "Empty filename"}), 400

    filename = secure_filename(upload.filename)
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTS and ext not in ALLOWED_VIDEO_EXTS:
        return jsonify({"msg": f"Unsupported media type '{ext}'"}), 400

    camera_id = request.form.get("camera_id", type=int) or 1
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    saved_path = os.path.join(Config.UPLOAD_FOLDER, f"{int(time.time())}_{filename}")
    upload.save(saved_path)

    try:
        if ext in ALLOWED_VIDEO_EXTS:
            vid_res = detector.detect_video(saved_path, camera_id=camera_id)
            counts = vid_res["last_counts"]
            detections = vid_res["last_detections"]
            frames_processed = vid_res["frames_processed"]
            unique_tracks = vid_res["unique_tracked_vehicles"]
        else:
            _, counts, detections = detector.detect(saved_path, camera_id=camera_id, use_tracker=False)
            frames_processed = 1
            unique_tracks = len(detections)

        density_info = density_engine.calculate_density(counts)
        signal_rec = signal_optimizer.optimize_signal(density_info["density_score"], counts, camera_id)
        heatmap_b64 = heatmap_gen.generate(detections)

        return jsonify({
            "camera_id": camera_id,
            "frames_processed": frames_processed,
            "unique_tracked_vehicles": unique_tracks,
            "vehicle_counts": counts,
            "detections": detections,
            "density": density_info,
            "signal_recommendation": signal_rec,
            "heatmap": heatmap_b64,
            "is_simulated": detector.is_simulated,
            "data_source": "simulation" if detector.is_simulated else "real_yolo_inference",
        }), 200
    except Exception as e:
        logger.error("Media analysis failed for %s: %s", filename, e)
        return jsonify({"msg": f"Failed to analyze media: {str(e)}"}), 500
    finally:
        if os.path.exists(saved_path):
            try:
                os.remove(saved_path)
            except OSError:
                pass


@analytics_bp.route("/import-csv", methods=["POST"])
@jwt_required()
@role_required("owner")
def import_traffic_csv():
    """
    Validates, deduplicates, computes missing PCU metrics, and ingests external traffic CSV rows.
    """
    if "file" not in request.files:
        return jsonify({"msg": "No CSV file uploaded"}), 400

    upload = request.files["file"]
    if not upload or not upload.filename:
        return jsonify({"msg": "Empty filename"}), 400

    if os.path.splitext(secure_filename(upload.filename))[1].lower() != ".csv":
        return jsonify({"msg": "Only .csv files are supported"}), 400

    try:
        df = pd.read_csv(upload.stream)
    except Exception as e:
        return jsonify({"msg": f"Failed to parse CSV: {str(e)}"}), 400

    cam_rows = db.execute_query("SELECT id FROM cameras", fetch=True)
    valid_ids = {r[0] for r in cam_rows} if cam_rows else set()

    cleaned_df, report = validate_and_clean_traffic_df(df, valid_camera_ids=valid_ids, density_engine=density_engine)
    if cleaned_df.empty:
        return jsonify({"msg": "No valid traffic records after validation", "validation": report}), 400

    records = [
        (
            int(row["camera_id"]),
            row["timestamp"].to_pydatetime(),
            int(row["vehicle_count"]),
            int(row["car_count"]),
            int(row["bike_count"]),
            int(row["bus_count"]),
            int(row["truck_count"]),
            int(row["auto_rickshaw_count"]),
            float(row["congestion_score"]),
            float(row["average_speed"]),
            bool(row["incident_flag"]),
        )
        for _, row in cleaned_df.iterrows()
    ]

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            execute_values(
                cur,
                """
                INSERT INTO traffic_data (
                    camera_id, timestamp, vehicle_count, car_count, bike_count, bus_count,
                    truck_count, auto_rickshaw_count, congestion_score, average_speed, incident_flag
                ) VALUES %s
                """,
                records,
            )
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error("CSV ingestion DB insert failed: %s", e)
        return jsonify({"msg": "Failed to insert validated CSV records"}), 500
    finally:
        db.put_connection(conn)

    cache.delete(OVERVIEW_CACHE_KEY)
    return jsonify({
        "msg": "Traffic CSV validated and ingested successfully",
        "validation": report,
    }), 201


@analytics_bp.route("/history/<int:camera_id>", methods=["GET"])
@jwt_required()
def traffic_history(camera_id):
    query = """
        SELECT
            date_trunc('hour', timestamp) AS hr,
            ROUND(AVG(congestion_score), 2) AS avg_density,
            ROUND(AVG(vehicle_count), 0) AS avg_total,
            ROUND(AVG(car_count), 0) AS avg_car,
            ROUND(AVG(bike_count), 0) AS avg_bike,
            ROUND(AVG(bus_count), 0) AS avg_bus,
            ROUND(AVG(truck_count), 0) AS avg_truck,
            ROUND(AVG(auto_rickshaw_count), 0) AS avg_rickshaw,
            ROUND(AVG(average_speed), 1) AS avg_speed
        FROM traffic_data
        WHERE camera_id = %s
        GROUP BY hr
        ORDER BY hr DESC
        LIMIT 24
    """
    rows = list(reversed(db.execute_query(query, (camera_id,), fetch=True) or []))

    history = [
        {
            "timestamp": r[0].isoformat() if r[0] else None,
            "hour": r[0].strftime("%H:%M") if r[0] else "",
            "density_score": float(r[1]) if r[1] is not None else 0.0,
            "vehicle_count": int(r[2]) if r[2] is not None else 0,
            "counts": {
                "car": int(r[3]) if r[3] is not None else 0,
                "bike": int(r[4]) if r[4] is not None else 0,
                "bus": int(r[5]) if r[5] is not None else 0,
                "truck": int(r[6]) if r[6] is not None else 0,
                "rickshaw": int(r[7]) if r[7] is not None else 0,
            },
            "average_speed": float(r[8]) if r[8] is not None else 0.0,
        }
        for r in rows
    ]

    return jsonify(history), 200


@analytics_bp.route("/alerts", methods=["GET"])
@jwt_required()
def all_alerts():
    query = """
        SELECT a.id, a.camera_id, c.name, a.type, a.description, a.severity, a.status, a.timestamp
        FROM alerts a
        JOIN cameras c ON a.camera_id = c.id
        ORDER BY a.status ASC, a.timestamp DESC
        LIMIT 50
    """
    rows = db.execute_query(query, fetch=True)

    alerts = [
        {
            "id": r[0],
            "camera_id": r[1],
            "camera_name": r[2],
            "type": r[3],
            "description": r[4],
            "severity": r[5],
            "status": r[6],
            "timestamp": r[7].isoformat() if r[7] else None,
        }
        for r in rows
    ]

    return jsonify(alerts), 200


@analytics_bp.route("/alerts/<int:alert_id>/resolve", methods=["POST"])
@jwt_required()
def resolve_alert(alert_id):
    rows = db.execute_query("SELECT id FROM alerts WHERE id = %s", (alert_id,), fetch=True)
    if not rows:
        return jsonify({"msg": "Alert not found"}), 404

    try:
        db.execute_non_query("UPDATE alerts SET status = 'resolved' WHERE id = %s", (alert_id,))
        cache.delete(OVERVIEW_CACHE_KEY)
        return jsonify({"msg": "Alert marked as resolved"}), 200
    except Exception as e:
        logger.error("Failed to resolve alert %s: %s", alert_id, e)
        return jsonify({"msg": "Failed to resolve alert"}), 500


@analytics_bp.route("/alerts/simulate", methods=["POST"])
@jwt_required()
def simulate_alert():
    cameras = db.execute_query("SELECT id, name FROM cameras WHERE status = 'active'", fetch=True)
    if not cameras:
        return jsonify({"msg": "No active cameras available to simulate alerts"}), 400

    camera_id, name = random.choice(cameras)
    definitions = [
        ("accident", f"Multi-vehicle collision blocking 2 lanes near {name}", "critical"),
        ("wrong_side", f"Motorcycle detected riding counter-flow near {name}", "high"),
        ("camera_offline", f"Surveillance feed connection timeout logged for {name}", "medium"),
        ("sudden_congestion", f"Sudden velocity drop of 60% logged within 2 mins near {name}", "high"),
        ("ambulance_detection", f"Emergency transit response: Ambulance priority clearing requested near {name}", "low"),
    ]
    a_type, desc, severity = random.choice(definitions)

    insert_query = """
        INSERT INTO alerts (camera_id, type, description, severity, status)
        VALUES (%s, %s, %s, %s, 'active')
        RETURNING id, timestamp
    """
    try:
        res = db.execute_query(insert_query, (camera_id, a_type, desc, severity), fetch=True)
        alert_id = res[0][0]
        timestamp = res[0][1].isoformat() if res[0][1] else None
        cache.delete(OVERVIEW_CACHE_KEY)

        payload = {
            "id": alert_id,
            "camera_id": camera_id,
            "camera_name": name,
            "type": a_type,
            "description": desc,
            "severity": severity,
            "status": "active",
            "timestamp": timestamp,
        }
        try:
            from app import socketio
            socketio.emit("new_alert", payload)
        except Exception as ws_err:
            logger.warning("Failed to broadcast simulated alert via WebSockets: %s", ws_err)

        return jsonify(payload), 201
    except Exception as e:
        logger.error("Failed to simulate alert: %s", e)
        return jsonify({"msg": "Failed to simulate alert"}), 500
