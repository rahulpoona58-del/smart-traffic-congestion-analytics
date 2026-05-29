import time
import random
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.database import db
from app.config import Config

# Import AI Engines
from ai_models.yolo_detector import YOLODetector
from ai_models.density_engine import TrafficDensityEngine
from ai_models.signal_optimizer import SmartSignalOptimizer
from ai_models.heatmap_generator import HeatmapGenerator
from ai_models.incident_detector import IncidentDetector

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")

# Instantiate AI models
# Read simulation mode from config
detector = YOLODetector(force_simulation=Config.SIMULATION_MODE)
density_engine = TrafficDensityEngine()
signal_optimizer = SmartSignalOptimizer()
heatmap_gen = HeatmapGenerator()
incident_detector = IncidentDetector()

# Redis Cache Integration (graceful fallback if Redis is down)
import redis
try:
    r_client = redis.from_url(Config.REDIS_URL, socket_timeout=1)
except Exception:
    r_client = None

@analytics_bp.route("/overview-stats", methods=["GET"])
@jwt_required()
def overview_stats():
    # 1. Total & Active Cameras
    cam_query = "SELECT COUNT(*), COUNT(*) FILTER (WHERE status = 'active') FROM cameras"
    cam_rows = db.execute_query(cam_query, fetch=True)
    total_camps, active_camps = cam_rows[0] if cam_rows else (0, 0)
    
    # 2. Current Average Density (from most recent record of each active camera)
    density_query = """
        WITH latest_records AS (
            SELECT DISTINCT ON (camera_id) camera_id, density_score, congestion_level
            FROM traffic_data
            ORDER BY camera_id, timestamp DESC
        )
        SELECT AVG(density_score), 
               COUNT(*) FILTER (WHERE congestion_level IN ('high', 'critical'))
        FROM latest_records
        JOIN cameras ON latest_records.camera_id = cameras.id
        WHERE cameras.status = 'active'
    """
    dens_rows = db.execute_query(density_query, fetch=True)
    avg_density, congestion_bottlenecks = dens_rows[0] if dens_rows else (0.0, 0)
    avg_density = float(avg_density) if avg_density is not None else 0.0

    # 3. Count of Active Alerts
    alert_query = "SELECT COUNT(*) FROM alerts WHERE status = 'active'"
    alert_rows = db.execute_query(alert_query, fetch=True)
    active_alerts = alert_rows[0][0] if alert_rows else 0

    # 4. Total vehicle count today
    today_vehicle_query = """
        SELECT COALESCE(SUM(vehicle_count), 0) 
        FROM traffic_data 
        WHERE timestamp >= NOW() - INTERVAL '24 hours'
    """
    vehicle_rows = db.execute_query(today_vehicle_query, fetch=True)
    vehicles_processed = vehicle_rows[0][0] if vehicle_rows else 0

    return jsonify({
        "total_cameras": total_camps,
        "active_cameras": active_camps,
        "average_density": round(avg_density, 2),
        "congestion_bottlenecks": congestion_bottlenecks,
        "active_alerts": active_alerts,
        "vehicles_processed_24h": vehicles_processed
    }), 200

@analytics_bp.route("/live/<int:camera_id>", methods=["GET"])
@jwt_required()
def live_analytics(camera_id):
    # Verify camera exists and is active
    cam_query = "SELECT id, name, status FROM cameras WHERE id = %s"
    cam_rows = db.execute_query(cam_query, (camera_id,), fetch=True)
    if not cam_rows:
        return jsonify({"msg": "Camera not found"}), 404
        
    cam_id, cam_name, cam_status = cam_rows[0]
    
    # 1. Run YOLO Detector (loads mock or real yolov8n.pt)
    # We supply a blank black/gray image placeholder to the detector which draws detections
    # In a production environment, this would capture a frame from the RTSP stream URL
    _, counts, detections = detector.detect(None, camera_id=camera_id)
    
    # 2. Run Density Engine
    density_info = density_engine.calculate_density(counts)
    density_score = density_info["density_score"]
    congestion_level = density_info["congestion_level"]
    total_vehicles = density_info["total_vehicles"]
    
    # 3. Generate Bounding Boxes Heatmap
    # Returns base64 representation of OpenCV blended heatmap image
    heatmap_b64 = heatmap_gen.generate(detections)
    
    # 4. Optimize Signal
    signal_recommendation = signal_optimizer.optimize_signal(density_score, counts, camera_id)
    
    # 5. Check for Incident Alerts
    new_incidents = incident_detector.process_frame_data(camera_id, density_score, detections)
    
    # Write alerts to database
    for inc in new_incidents:
        # Check if identical alert is already active to prevent duplicates
        dup_query = "SELECT id FROM alerts WHERE camera_id = %s AND type = %s AND status = 'active' AND timestamp >= NOW() - INTERVAL '5 minutes'"
        if not db.execute_query(dup_query, (camera_id, inc["type"]), fetch=True):
            insert_alert = """
                INSERT INTO alerts (camera_id, type, description, severity, status)
                VALUES (%s, %s, %s, %s, 'active')
            """
            db.execute_non_query(insert_alert, (camera_id, inc["type"], inc["description"], inc["severity"]))

    # 6. Throttle database logging to avoid flooding tables
    # Check Redis cache or database for last logged record (e.g. 10 second limit)
    cache_key = f"traffic_log_throttle:{camera_id}"
    should_log = False
    
    if r_client:
        try:
            if not r_client.exists(cache_key):
                should_log = True
                # Set key with 10 second expiration
                r_client.setex(cache_key, 10, "1")
        except Exception:
            should_log = True
    else:
        # DB-based throttle fallback
        last_log_query = "SELECT timestamp FROM traffic_data WHERE camera_id = %s ORDER BY timestamp DESC LIMIT 1"
        last_log = db.execute_query(last_log_query, (camera_id,), fetch=True)
        if not last_log or (time.time() - last_log[0][0].timestamp()) > 10.0:
            should_log = True

    if should_log:
        # Log traffic density measurement
        log_td_query = """
            INSERT INTO traffic_data (camera_id, density_score, congestion_level, vehicle_count)
            VALUES (%s, %s, %s, %s) RETURNING id
        """
        td_rows = db.execute_query(log_td_query, (camera_id, density_score, congestion_level, total_vehicles), fetch=True)
        
        if td_rows:
            td_id = td_rows[0][0]
            # Log specific vehicle distributions
            log_vc_query = """
                INSERT INTO vehicle_counts (traffic_data_id, car, bike, bus, truck, rickshaw)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            db.execute_non_query(log_vc_query, (
                td_id, counts["car"], counts["bike"], counts["bus"], counts["truck"], counts["rickshaw"]
            ))

    # Fetch recent active alerts for this camera
    active_alerts_query = "SELECT id, type, description, severity, timestamp FROM alerts WHERE camera_id = %s AND status = 'active' ORDER BY timestamp DESC"
    alert_rows = db.execute_query(active_alerts_query, (camera_id,), fetch=True)
    alerts_list = []
    for ar in alert_rows:
        alerts_list.append({
            "id": ar[0],
            "type": ar[1],
            "description": ar[2],
            "severity": ar[3],
            "timestamp": ar[4].isoformat() if ar[4] else None
        })

    return jsonify({
        "camera_id": camera_id,
        "camera_name": cam_name,
        "density_score": density_score,
        "congestion_level": congestion_level,
        "vehicle_counts": counts,
        "total_vehicles": total_vehicles,
        "heatmap": heatmap_b64,
        "signal_recommendation": signal_recommendation,
        "active_alerts": alerts_list
    }), 200

@analytics_bp.route("/history/<int:camera_id>", methods=["GET"])
@jwt_required()
def traffic_history(camera_id):
    # Fetch past 24 hourly averages of traffic density & vehicle distributions
    # Grouping logs by hour to construct neat chart arrays
    query = """
        SELECT 
            date_trunc('hour', td.timestamp) AS hr,
            ROUND(AVG(td.density_score), 2) AS avg_density,
            ROUND(AVG(td.vehicle_count), 0) AS avg_total,
            ROUND(AVG(vc.car), 0) AS avg_car,
            ROUND(AVG(vc.bike), 0) AS avg_bike,
            ROUND(AVG(vc.bus), 0) AS avg_bus,
            ROUND(AVG(vc.truck), 0) AS avg_truck,
            ROUND(AVG(vc.rickshaw), 0) AS avg_rickshaw
        FROM traffic_data td
        LEFT JOIN vehicle_counts vc ON vc.traffic_data_id = td.id
        WHERE td.camera_id = %s AND td.timestamp >= NOW() - INTERVAL '24 hours'
        GROUP BY hr
        ORDER BY hr ASC
    """
    rows = db.execute_query(query, (camera_id,), fetch=True)
    
    history = []
    for r in rows:
        history.append({
            "timestamp": r[0].isoformat() if r[0] else None,
            "hour": r[0].strftime("%H:%M") if r[0] else "",
            "density_score": float(r[1]) if r[1] is not None else 0.0,
            "vehicle_count": int(r[2]) if r[2] is not None else 0,
            "counts": {
                "car": int(r[3]) if r[3] is not None else 0,
                "bike": int(r[4]) if r[4] is not None else 0,
                "bus": int(r[5]) if r[5] is not None else 0,
                "truck": int(r[6]) if r[6] is not None else 0,
                "rickshaw": int(r[7]) if r[7] is not None else 0
            }
        })
        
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
    
    alerts = []
    for r in rows:
        alerts.append({
            "id": r[0],
            "camera_id": r[1],
            "camera_name": r[2],
            "type": r[3],
            "description": r[4],
            "severity": r[5],
            "status": r[6],
            "timestamp": r[7].isoformat() if r[7] else None
        })
        
    return jsonify(alerts), 200

@analytics_bp.route("/alerts/<int:alert_id>/resolve", methods=["POST"])
@jwt_required()
def resolve_alert(alert_id):
    query = "UPDATE alerts SET status = 'resolved' WHERE id = %s"
    try:
        db.execute_non_query(query, (alert_id,))
        return jsonify({"msg": "Alert marked as resolved"}), 200
    except Exception as e:
        return jsonify({"msg": f"Failed to resolve alert: {str(e)}"}), 500
