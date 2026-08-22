from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.auth import role_required
from app.database import db

cameras_bp = Blueprint("cameras", __name__, url_prefix="/api/cameras")

@cameras_bp.route("", methods=["GET"])
@jwt_required()
def list_cameras():
    zone_filter = request.args.get("zone")
    
    # High-performance CTE joining cameras with their latest telemetry records
    query = """
        WITH latest_records AS (
            SELECT DISTINCT ON (camera_id) camera_id, timestamp, vehicle_count, congestion_score
            FROM traffic_data
            ORDER BY camera_id, timestamp DESC
        )
        SELECT 
            c.id, c.name, c.location, c.zone, c.stream_url, c.status, c.latitude, c.longitude, c.ip_address, c.uptime,
            lr.timestamp, lr.vehicle_count, lr.congestion_score
        FROM cameras c
        LEFT JOIN latest_records lr ON c.id = lr.camera_id
    """
    
    params = []
    if zone_filter:
        query += " WHERE c.zone = %s"
        params.append(zone_filter)
        
    query += " ORDER BY c.id ASC"
    
    rows = db.execute_query(query, params, fetch=True)
    
    cameras = []
    for r in rows:
        cameras.append({
            "id": r[0],
            "name": r[1],
            "location": r[2],
            "zone": r[3],
            "stream_url": r[4],
            "status": r[5],
            "latitude": float(r[6]) if r[6] is not None else None,
            "longitude": float(r[7]) if r[7] is not None else None,
            "ip_address": r[8],
            "uptime": float(r[9]) if r[9] is not None else 99.5,
            "last_activity": r[10].isoformat() if r[10] else None,
            "vehicle_count": int(r[11]) if r[11] is not None else 0,
            "congestion_score": float(r[12]) if r[12] is not None else 0.0,
            "health_status": "online" if r[5] == "active" else "offline"
        })
        
    return jsonify(cameras), 200

@cameras_bp.route("/<int:camera_id>", methods=["GET"])
@jwt_required()
def get_camera(camera_id):
    query = """
        WITH latest_records AS (
            SELECT DISTINCT ON (camera_id) camera_id, timestamp, vehicle_count, congestion_score
            FROM traffic_data
            ORDER BY camera_id, timestamp DESC
        )
        SELECT 
            c.id, c.name, c.location, c.zone, c.stream_url, c.status, c.latitude, c.longitude, c.ip_address, c.uptime,
            lr.timestamp, lr.vehicle_count, lr.congestion_score
        FROM cameras c
        LEFT JOIN latest_records lr ON c.id = lr.camera_id
        WHERE c.id = %s
    """
    rows = db.execute_query(query, (camera_id,), fetch=True)
    
    if not rows:
        return jsonify({"msg": "Camera not found"}), 404
        
    r = rows[0]
    camera = {
        "id": r[0],
        "name": r[1],
        "location": r[2],
        "zone": r[3],
        "stream_url": r[4],
        "status": r[5],
        "latitude": float(r[6]) if r[6] is not None else None,
        "longitude": float(r[7]) if r[7] is not None else None,
        "ip_address": r[8],
        "uptime": float(r[9]) if r[9] is not None else 99.5,
        "last_activity": r[10].isoformat() if r[10] else None,
        "vehicle_count": int(r[11]) if r[11] is not None else 0,
        "congestion_score": float(r[12]) if r[12] is not None else 0.0,
        "health_status": "online" if r[5] == "active" else "offline"
    }
    
    return jsonify(camera), 200

@cameras_bp.route("", methods=["POST"])
@jwt_required()
@role_required("owner")
def add_camera():
    data = request.get_json() or {}
    name = data.get("name")
    location = data.get("location")
    zone = data.get("zone", "Central")
    stream_url = data.get("stream_url", "")
    status = data.get("status", "active")
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    ip_address = data.get("ip_address", "")
    
    if not name or not location:
        return jsonify({"msg": "Missing required fields (name, location)"}), 400
        
    query = """
        INSERT INTO cameras (name, location, zone, stream_url, status, latitude, longitude, ip_address)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
    """
    params = (name, location, zone, stream_url, status, latitude, longitude, ip_address)
    
    try:
        rows = db.execute_query(query, params, fetch=True)
        new_id = rows[0][0]
        return jsonify({"msg": "Camera added successfully", "id": new_id}), 201
    except Exception as e:
        return jsonify({"msg": f"Failed to create camera: {str(e)}"}), 500

@cameras_bp.route("/<int:camera_id>", methods=["PUT"])
@jwt_required()
@role_required("owner")
def update_camera(camera_id):
    data = request.get_json() or {}
    
    # Verify camera exists
    check_query = "SELECT id FROM cameras WHERE id = %s"
    if not db.execute_query(check_query, (camera_id,), fetch=True):
        return jsonify({"msg": "Camera not found"}), 404
        
    name = data.get("name")
    location = data.get("location")
    zone = data.get("zone")
    stream_url = data.get("stream_url")
    status = data.get("status")
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    ip_address = data.get("ip_address")
    
    if not name or not location:
        return jsonify({"msg": "Missing required fields (name, location)"}), 400

    query = """
        UPDATE cameras 
        SET name = %s, location = %s, zone = %s, stream_url = %s, status = %s, latitude = %s, longitude = %s, ip_address = %s
        WHERE id = %s
    """
    params = (name, location, zone, stream_url, status, latitude, longitude, ip_address, camera_id)
    
    try:
        db.execute_non_query(query, params)
        return jsonify({"msg": "Camera updated successfully"}), 200
    except Exception as e:
        return jsonify({"msg": f"Failed to update camera: {str(e)}"}), 500

@cameras_bp.route("/<int:camera_id>", methods=["DELETE"])
@jwt_required()
@role_required("owner")
def delete_camera(camera_id):
    # Verify camera exists
    check_query = "SELECT id FROM cameras WHERE id = %s"
    if not db.execute_query(check_query, (camera_id,), fetch=True):
        return jsonify({"msg": "Camera not found"}), 404
        
    query = "DELETE FROM cameras WHERE id = %s"
    try:
        db.execute_non_query(query, (camera_id,))
        return jsonify({"msg": "Camera deleted successfully"}), 200
    except Exception as e:
        return jsonify({"msg": f"Failed to delete camera: {str(e)}"}), 500
