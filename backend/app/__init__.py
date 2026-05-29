from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from app.config import Config
from app.database import db

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize configuration directories
    config_class.init_app(app)

    # Enable Cross-Origin Resource Sharing (CORS)
    # Allows absolute flexibility for Vite frontend queries
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Setup the Flask-JWT-Extended extension
    jwt = JWTManager(app)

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

    app.register_blueprint(auth_bp)
    app.register_blueprint(cameras_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(predictions_bp)
    app.register_blueprint(reports_bp)

    # Health Check API
    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "healthy", 
            "service": "Smart Traffic Analytics API",
            "simulation_mode": app.config["SIMULATION_MODE"]
        }), 200

    # Global Error Handlers
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"msg": "Endpoint not found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        import traceback
        traceback.print_exc()
        # Extract underlying exception detail if available
        original_err = getattr(e, "original_exception", e)
        return jsonify({"msg": f"Internal Server Error: {str(original_err)}"}), 500

    return app
