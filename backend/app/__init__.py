from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_socketio import SocketIO
import random
import time
from datetime import datetime
from threading import Thread
from app.config import Config
from app.database import db

# Initialize SocketIO instance with CORS allowed origins
socketio = SocketIO(cors_allowed_origins="*")

def background_telemetry_broadcast():
    """
    Background worker thread emitting real-time telemetry packets
    to all connected WebSocket clients every second.
    """
    print("[WS] Background real-time telemetry broadcaster started.")
    while True:
        try:
            # Generate slight dynamic fluctuations to make dashboards feel alive
            current_time = datetime.now()
            hour = current_time.hour
            is_rush_hour = hour in (8, 9, 10, 17, 18, 19, 20)
            
            # Base congestion load
            base_congestion = 62.40 if is_rush_hour else 34.80
            congestion_index = float(round(base_congestion + random.random() * 4.0 - 2.0, 2))
            
            # Base speed
            base_speed = 22.5 if is_rush_hour else 48.0
            average_speed = float(round(base_speed + random.random() * 3.0 - 1.5, 1))
            
            # Emit live telemetry payload
            socketio.emit("live_telemetry", {
                "timestamp": current_time.isoformat(),
                "vehicles_today": 105400 + int(time.time() % 3600 * 2) + random.randint(-5, 5),
                "congestion_index": congestion_score_to_level_mapping(congestion_index),
                "average_speed": average_speed,
                "congestion_score": congestion_index,
                "active_incidents": random.randint(3, 6),
                "camera_uptime": 98.45,
                # Dynamic ping metrics for the first 5 cameras
                "live_cameras": {
                    str(cam_id): {
                        "congestion_score": float(round(max(5.0, min(99.5, (45.0 if is_rush_hour else 20.0) + random.random() * 20.0 - 10.0)), 2)) if cam_id != 5 else 0.0,
                        "vehicle_count": random.randint(12, 42) if cam_id != 5 else 0,
                        "average_speed": float(round(max(5.0, min(80.0, (18.0 if is_rush_hour else 45.0) + random.random() * 10.0 - 5.0)), 1)) if cam_id != 5 else 0.0,
                        "latency": float(round(8.0 + random.random() * 12.0, 1)) if cam_id != 5 else 999.0,
                        "packet_loss": float(round(random.random() * 0.1, 2)) if cam_id != 5 else 100.0,
                        "health_status": "online" if cam_id != 5 else "offline"
                    } for cam_id in range(1, 6)
                }
            })
        except Exception as e:
            print(f"[WS] Error in background telemetry emission: {e}")
        time.sleep(1.0)

def congestion_score_to_level_mapping(score):
    if score < 30.0: return "Low"
    elif score < 60.0: return "Medium"
    elif score < 80.0: return "High"
    return "Critical"

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize configuration directories
    config_class.init_app(app)

    # Enable Cross-Origin Resource Sharing (CORS)
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Setup Flask-JWT-Extended
    jwt = JWTManager(app)

    # Setup Flask-SocketIO
    socketio.init_app(app)

    # Register JWT error handlers
    @jwt.unauthorized_loader
    def unauthorized_response(callback):
        return jsonify({"msg": "Missing Authorization Header"}), 401

    @jwt.invalid_token_loader
    def invalid_token_response(callback):
        return jsonify({"msg": "Signature verification failed"}), 401

    @jwt.expired_token_loader
    def expired_token_response(jwt_header, jwt_payload):
        return jsonify({"msg": "Token has expired"}), 401

    # Run Database Migrations and Seed data
    try:
        db.run_migrations_and_seed()
    except Exception as e:
        print(f"CRITICAL: Failed to run database migrations during startup: {e}")

    # Register Blueprints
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

    # Health Check API
    @app.route("/health", methods=["GET"])
    def health():
        db_status = "unhealthy"
        redis_status = "offline"
        
        # Check database connection pool
        try:
            db_res = db.execute_query("SELECT 1", fetch=True)
            if db_res and db_res[0][0] == 1:
                db_status = "healthy"
        except Exception as e:
            db_status = f"unhealthy: {str(e)}"
            
        # Check Redis connection pool
        try:
            from app.routes.analytics import r_client
            if r_client is not None:
                if r_client.ping():
                    redis_status = "healthy"
            else:
                redis_status = "offline (no client)"
        except Exception as e:
            redis_status = f"unhealthy: {str(e)}"
            
        status_code = 200 if db_status == "healthy" else 503
        
        return jsonify({
            "status": "healthy" if status_code == 200 else "unhealthy", 
            "service": "Smart Traffic Analytics API",
            "database": db_status,
            "redis": redis_status,
            "simulation_mode": app.config["SIMULATION_MODE"]
        }), status_code

    # Global Error Handlers
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"msg": "Endpoint not found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        import traceback
        traceback.print_exc()
        original_err = getattr(e, "original_exception", e)
        return jsonify({"msg": f"Internal Server Error: {str(original_err)}"}), 500

    # Start the real-time WebSocket broadcaster thread
    websocket_thread = Thread(target=background_telemetry_broadcast)
    websocket_thread.daemon = True
    websocket_thread.start()

    return app
