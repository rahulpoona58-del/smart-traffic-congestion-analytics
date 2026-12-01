import logging
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from app.database import db
from app.config import Config
from app.auth import role_required
from ai_models.lstm_predictor import LSTMPredictor

logger = logging.getLogger("traffic.predictions")
predictions_bp = Blueprint("predictions", __name__, url_prefix="/api/predictions")

predictor = LSTMPredictor(force_simulation=Config.SIMULATION_MODE)


@predictions_bp.route("/forecast/<int:camera_id>", methods=["GET"])
@jwt_required()
def get_forecast(camera_id):
    cam_rows = db.execute_query("SELECT name FROM cameras WHERE id = %s", (camera_id,), fetch=True)
    if not cam_rows:
        return jsonify({"msg": "Camera not found"}), 404
    camera_name = cam_rows[0][0]

    # Fetch up to 12 most recent real historical density records for this camera
    hist_rows = db.execute_query(
        """
        SELECT congestion_score FROM traffic_data
        WHERE camera_id = %s
        ORDER BY timestamp DESC
        LIMIT 12
        """,
        (camera_id,),
        fetch=True,
    )
    recent_sequence = [float(r[0]) for r in reversed(hist_rows)] if hist_rows else []
    current_density = recent_sequence[-1] if recent_sequence else 35.0

    forecasts = []
    for horizon in (15, 30, 60, 1440):
        pred = predictor.predict(recent_sequence, current_density, camera_id, horizon)

        db.execute_non_query(
            """
            INSERT INTO predictions (camera_id, time_horizon, predicted_density, predicted_congestion_level)
            VALUES (%s, %s, %s, %s)
            """,
            (camera_id, horizon, pred["predicted_density"], pred["predicted_congestion_level"]),
        )

        forecasts.append({
            "time_horizon_mins": horizon,
            "predicted_density": pred["predicted_density"],
            "predicted_congestion_level": pred["predicted_congestion_level"],
            "model_type": pred.get("model_type", "DiurnalCyclicalFallback"),
        })

    return jsonify({
        "camera_id": camera_id,
        "camera_name": camera_name,
        "current_density": current_density,
        "sequence_points": len(recent_sequence),
        "forecasts": forecasts,
    }), 200


@predictions_bp.route("/train", methods=["POST"])
@jwt_required()
@role_required("owner")
def trigger_training():
    rows = db.execute_query(
        "SELECT congestion_score FROM traffic_data ORDER BY timestamp ASC LIMIT 500",
        fetch=True,
    )

    if not rows or len(rows) < 22:
        return jsonify({
            "status": "error",
            "msg": "Insufficient traffic data in database to train LSTM network. Need at least 22 logs.",
        }), 400

    training_data = [float(r[0]) for r in rows]

    try:
        results = predictor.train_pipeline(training_data)
        if results["status"] == "success":
            return jsonify({
                "msg": "Forecasting pipeline training completed.",
                "epochs": results["epochs"],
                "loss": results["loss"],
                "val_mae": results.get("val_mae"),
                "val_rmse": results.get("val_rmse"),
                "architecture": results["model"],
            }), 200
        return jsonify({"msg": f"Training failed: {results.get('message', 'Unknown error')}"}), 500
    except Exception as e:
        logger.error("Neural pipeline exception: %s", e)
        return jsonify({"msg": "Neural pipeline training failed"}), 500
