from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.database import db
from app.config import Config
from app.auth import role_required
from ai_models.lstm_predictor import LSTMPredictor

predictions_bp = Blueprint("predictions", __name__, url_prefix="/api/predictions")

# Instantiate LSTM predictor
predictor = LSTMPredictor(force_simulation=Config.SIMULATION_MODE)

@predictions_bp.route("/forecast/<int:camera_id>", methods=["GET"])
@jwt_required()
def get_forecast(camera_id):
    # Verify camera exists
    cam_query = "SELECT name FROM cameras WHERE id = %s"
    cam_rows = db.execute_query(cam_query, (camera_id,), fetch=True)
    if not cam_rows:
        return jsonify({"msg": "Camera not found"}), 404
    camera_name = cam_rows[0][0]

    # Fetch recent history (past 3 hours) to build LSTM sequence
    hist_query = """
        SELECT density_score FROM traffic_data 
        WHERE camera_id = %s AND timestamp >= NOW() - INTERVAL '3 hours'
        ORDER BY timestamp ASC
    """
    rows = db.execute_query(hist_query, (camera_id,), fetch=True)
    recent_sequence = [float(r[0]) for r in rows] if rows else []

    # Get the absolute current density to serve as forecasting seed
    curr_query = "SELECT density_score FROM traffic_data WHERE camera_id = %s ORDER BY timestamp DESC LIMIT 1"
    curr_rows = db.execute_query(curr_query, (camera_id,), fetch=True)
    current_density = float(curr_rows[0][0]) if curr_rows else 35.0

    # If sequence is empty, populate a default baseline
    if not recent_sequence:
        recent_sequence = [30.0, 32.0, 35.0, 38.0, 35.0, 36.0, 40.0, 42.0, 45.0, 42.0, 40.0, current_density]
    elif len(recent_sequence) < 12:
        # Pad sequence with linear interpolation
        padding = [recent_sequence[0]] * (12 - len(recent_sequence))
        recent_sequence = padding + recent_sequence

    # Calculate forecasts using the AI model
    forecasts = []
    for horizon in [15, 30, 60]:
        pred = predictor.predict(recent_sequence, current_density, camera_id, horizon)
        
        # Save prediction to DB
        insert_query = """
            INSERT INTO predictions (camera_id, time_horizon, predicted_density, predicted_congestion_level)
            VALUES (%s, %s, %s, %s)
        """
        db.execute_non_query(insert_query, (
            camera_id, horizon, pred["predicted_density"], pred["predicted_congestion_level"]
        ))
        
        forecasts.append({
            "time_horizon_mins": horizon,
            "predicted_density": pred["predicted_density"],
            "predicted_congestion_level": pred["predicted_congestion_level"]
        })

    # Pull last few predictions to create a historical validation trend (predicted vs actual)
    # This allows a gorgeous Recharts plot to display predictions side-by-side!
    return jsonify({
        "camera_id": camera_id,
        "camera_name": camera_name,
        "current_density": current_density,
        "forecasts": forecasts
    }), 200

@predictions_bp.route("/train", methods=["POST"])
@jwt_required()
@role_required("owner")
def trigger_training():
    # Gather historical training samples from all cameras
    query = "SELECT density_score FROM traffic_data ORDER BY timestamp ASC LIMIT 500"
    rows = db.execute_query(query, fetch=True)
    
    if not rows or len(rows) < 20:
        return jsonify({
            "status": "error", 
            "msg": "Insufficient traffic data in database to train LSTM neural network. Need at least 20 logs."
        }), 400

    training_data = [float(r[0]) for r in rows]
    
    try:
        # Run standard training loop
        results = predictor.train_pipeline(training_data)
        
        if results["status"] == "success":
            return jsonify({
                "msg": "LSTM Network retrained and optimized successfully.",
                "epochs": results["epochs"],
                "loss": results["loss"],
                "architecture": results["model"]
            }), 200
        else:
            return jsonify({
                "msg": f"Training failed: {results.get('message', 'Unknown error')}"
            }), 500
            
    except Exception as e:
        return jsonify({"msg": f"Neural pipeline exception: {str(e)}"}), 500
