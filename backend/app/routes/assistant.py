import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.config import Config
from app.database import db

logger = logging.getLogger("traffic.assistant")
assistant_bp = Blueprint("assistant", __name__, url_prefix="/api/assistant")


@assistant_bp.route("/chat", methods=["POST"])
@jwt_required()
def assistant_chat():
    """
    SQL-backed assistant route that answers natural-language operational questions
    against PostgreSQL state without fabricating metrics.
    """
    data = request.get_json() or {}
    message = data.get("message", "").strip().lower()

    if not message:
        return jsonify({
            "response": "I am the TRAFFIC.AI Command Assistant. Ask me about congestion bottlenecks, active alerts, average speed, or camera status."
        }), 400

    try:
        if any(k in message for k in ["congest", "bottleneck", "traffic", "jam", "heavy"]):
            rows = db.execute_query(
                """
                WITH latest_records AS (
                    SELECT DISTINCT ON (camera_id) camera_id, congestion_score
                    FROM traffic_data
                    ORDER BY camera_id, timestamp DESC
                )
                SELECT c.name, lr.congestion_score, c.zone
                FROM latest_records lr
                JOIN cameras c ON lr.camera_id = c.id
                WHERE c.status = 'active' AND lr.congestion_score > 60.0
                ORDER BY lr.congestion_score DESC
                LIMIT 5
                """,
                fetch=True,
            )
            if rows:
                response_text = "Top congestion bottlenecks from latest node readings:\n\n"
                for r in rows:
                    response_text += f"- **{r[0]}** ({r[2]}): **{float(r[1])}% load**\n"
            else:
                response_text = "Surveillance data indicates that all active intersections are below 60.0% congestion load."

        elif any(k in message for k in ["alert", "accident", "incident", "disruption", "wrong-side", "parking"]):
            rows = db.execute_query(
                """
                SELECT a.type, a.description, c.name, a.severity
                FROM alerts a
                JOIN cameras c ON a.camera_id = c.id
                WHERE a.status = 'active'
                ORDER BY a.timestamp DESC
                LIMIT 5
                """,
                fetch=True,
            )
            if rows:
                response_text = f"Active incidents in PostgreSQL ({len(rows)} shown):\n\n"
                for r in rows:
                    sev_emoji = "🚨" if r[3] == "critical" else "⚠️"
                    response_text += f"{sev_emoji} **{r[0].replace('_', ' ').capitalize()}** at {r[2]}: *\"{r[1]}\"* (Severity: **{r[3].upper()}**)\n"
            else:
                response_text = "Zero active incidents are currently logged in the database."

        elif any(k in message for k in ["speed", "velocity", "flow", "fast", "slow"]):
            rows = db.execute_query(
                """
                WITH latest_records AS (
                    SELECT DISTINCT ON (camera_id) camera_id, average_speed
                    FROM traffic_data
                    ORDER BY camera_id, timestamp DESC
                )
                SELECT AVG(average_speed) FROM latest_records
                """,
                fetch=True,
            )
            avg_speed = float(rows[0][0]) if rows and rows[0][0] is not None else 0.0
            response_text = f"Latest average network flow speed across recorded cameras is **{round(avg_speed, 1)} km/h**."

        elif any(k in message for k in ["camera", "online", "active", "offline", "node", "status"]):
            rows = db.execute_query(
                "SELECT COUNT(*), COUNT(*) FILTER (WHERE status = 'active'), "
                "COALESCE(AVG(uptime) FILTER (WHERE status = 'active'), 0) FROM cameras",
                fetch=True,
            )
            total, active, avg_uptime = rows[0] if rows else (0, 0, 0.0)
            offline = (total or 0) - (active or 0)
            mode_label = "Simulation Mode" if Config.SIMULATION_MODE else "YOLOv8 Inference Mode"
            response_text = (
                f"Surveillance node directory audit:\n"
                f"- Total Configured Cameras: **{total} nodes**\n"
                f"- Active Streams: **{active} nodes** (Avg Uptime: {round(float(avg_uptime or 0.0), 2)}%)\n"
                f"- Offline/Maintenance: **{offline} nodes**\n"
                f"- Detection Pipeline: **{mode_label}**"
            )
        else:
            response_text = (
                "I am your **TRAFFIC.AI Control Assistant** backed by PostgreSQL.\n\n"
                "You can ask me:\n"
                "- *\"Show all active accidents and alerts\"*\n"
                "- *\"What is the average flow speed across the grid?\"*\n"
                "- *\"Are there heavy traffic bottlenecks right now?\"*\n"
                "- *\"How many cameras are online?\"*"
            )

    except Exception as e:
        logger.error("Assistant query failed: %s", e)
        response_text = "Unable to query traffic telemetry right now."

    return jsonify({"response": response_text}), 200
