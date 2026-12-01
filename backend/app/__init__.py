import importlib.util
import logging
import os
import platform
from datetime import datetime
from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_socketio import SocketIO
from app.config import Config
from app.database import db

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    psutil = None
    HAS_PSUTIL = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("traffic.api")

# Use threading async_mode so psycopg2 C sockets never deadlock a gevent event loop
socketio = SocketIO(cors_allowed_origins="*", async_mode="threading")


def congestion_score_to_level_mapping(score):
    if score < 30.0:
        return "Low"
    if score < 60.0:
        return "Medium"
    if score < 80.0:
        return "High"
    return "Critical"


def _query_live_telemetry():
    """Queries live aggregated metrics from PostgreSQL without fabricating values."""
    cam_rows = db.execute_query(
        "SELECT COUNT(*), COUNT(*) FILTER (WHERE status = 'active'), "
        "COALESCE(AVG(uptime) FILTER (WHERE status = 'active'), 0) FROM cameras",
        fetch=True,
    )
    total_cams, active_cams, avg_uptime = cam_rows[0] if cam_rows else (0, 0, 0.0)

    dens_rows = db.execute_query(
        """
        WITH latest_records AS (
            SELECT DISTINCT ON (camera_id) camera_id, congestion_score, average_speed
            FROM traffic_data
            ORDER BY camera_id, timestamp DESC
        )
        SELECT COALESCE(AVG(congestion_score), 0),
               COUNT(*) FILTER (WHERE congestion_score > 60.0),
               COALESCE(AVG(average_speed), 0)
        FROM latest_records lr
        JOIN cameras c ON lr.camera_id = c.id
        WHERE c.status = 'active'
        """,
        fetch=True,
    )
    avg_density, bottlenecks, avg_speed = dens_rows[0] if dens_rows else (0.0, 0, 0.0)

    alert_rows = db.execute_query("SELECT COUNT(*) FROM alerts WHERE status = 'active'", fetch=True)
    active_alerts = alert_rows[0][0] if alert_rows else 0

    veh_rows = db.execute_query(
        "SELECT COALESCE(SUM(vehicle_count), 0) FROM traffic_data WHERE timestamp >= NOW() - INTERVAL '24 hours'",
        fetch=True,
    )
    vehicles_24h = veh_rows[0][0] if veh_rows else 0

    return {
        "timestamp": datetime.now().isoformat(),
        "total_cameras": int(total_cams or 0),
        "active_cameras": int(active_cams or 0),
        "vehicles_today": int(vehicles_24h or 0),
        "congestion_score": round(float(avg_density or 0.0), 2),
        "congestion_index": congestion_score_to_level_mapping(float(avg_density or 0.0)),
        "average_speed": round(float(avg_speed or 0.0), 1),
        "congestion_bottlenecks": int(bottlenecks or 0),
        "active_incidents": int(active_alerts or 0),
        "camera_uptime": round(float(avg_uptime or 0.0), 2),
    }


def background_telemetry_broadcast():
    """
    Background worker emitting real PostgreSQL telemetry aggregates
    to connected WebSocket clients every 5 seconds.
    """
    logger.info("Background WebSocket telemetry broadcaster started.")
    while True:
        try:
            payload = _query_live_telemetry()
            socketio.emit("live_telemetry", payload)
        except Exception as e:
            logger.warning("Error in background telemetry emission: %s", e)
        socketio.sleep(5.0)


def create_app(config_class=Config, start_broadcaster=True):
    app = Flask(__name__)
    app.config.from_object(config_class)

    config_class.init_app(app)
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    jwt = JWTManager(app)
    socketio.init_app(app)

    @jwt.unauthorized_loader
    def unauthorized_response(callback):
        return jsonify({"msg": "Missing Authorization Header"}), 401

    @jwt.invalid_token_loader
    def invalid_token_response(callback):
        return jsonify({"msg": "Signature verification failed"}), 401

    @jwt.expired_token_loader
    def expired_token_response(jwt_header, jwt_payload):
        return jsonify({"msg": "Token has expired"}), 401

    try:
        db.run_migrations_and_seed()
    except Exception as e:
        logger.critical("Failed to run database migrations during startup: %s", e)

    from app.auth import auth_bp
    from app.routes.cameras import cameras_bp
    from app.routes.analytics import analytics_bp
    from app.routes.predictions import predictions_bp
    from app.routes.reports import reports_bp
    from app.routes.assistant import assistant_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(cameras_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(predictions_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(assistant_bp)

    @app.route("/health", methods=["GET"])
    def health():
        db_status = "unhealthy"
        redis_status = "offline"

        try:
            db_res = db.execute_query("SELECT 1", fetch=True)
            if db_res and db_res[0][0] == 1:
                db_status = "healthy"
        except Exception as e:
            db_status = f"unhealthy: {str(e)}"

        try:
            from app.routes.analytics import r_client
            if r_client is not None:
                if r_client.ping():
                    redis_status = "healthy"
            else:
                redis_status = "offline (no client)"
        except Exception as e:
            redis_status = f"offline ({type(e).__name__})"

        from ai_models.yolo_detector import HAS_YOLO
        from ai_models.heatmap_generator import HAS_OPENCV

        system_metrics = {
            "python_version": platform.python_version(),
            "platform": platform.system(),
            "has_opencv": HAS_OPENCV,
            "has_torch": importlib.util.find_spec("torch") is not None,
            "has_yolo": HAS_YOLO,
        }
        if HAS_PSUTIL:
            proc = psutil.Process(os.getpid())
            system_metrics["cpu_percent"] = psutil.cpu_percent(interval=None)
            system_metrics["process_memory_mb"] = round(proc.memory_info().rss / (1024 * 1024), 1)

        status_code = 200 if db_status == "healthy" else 503

        return jsonify({
            "status": "healthy" if status_code == 200 else "unhealthy",
            "service": "Smart Traffic Analytics API",
            "database": db_status,
            "redis": redis_status,
            "simulation_mode": app.config["SIMULATION_MODE"],
            "system": system_metrics,
        }), status_code

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"msg": "Endpoint not found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        logger.exception("Unhandled server exception")
        original_err = getattr(e, "original_exception", e)
        return jsonify({"msg": f"Internal Server Error: {str(original_err)}"}), 500

    if start_broadcaster and not app.config.get("TESTING", False):
        socketio.start_background_task(background_telemetry_broadcast)

    return app
