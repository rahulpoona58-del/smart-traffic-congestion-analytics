from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.auth import role_required
from app.database import db

cameras_bp = Blueprint("cameras", __name__, url_prefix="/api/cameras")

@cameras_bp.route("", methods=["GET"])
@jwt_required()
def list_cameras():
    query = "SELECT id, name, location, stream_url, status, latitude, longitude, ip_address, created_at FROM cameras ORDER BY id ASC"
    rows = db.execute_query(query, fetch=True)
    
    cameras = []
    for r in rows:
        cameras.append({
            "id": r[0],
            "name": r[1],
            "location": r[2],
            "stream_url": r[3],
            "status": r[4],
            "latitude": float(r[5]) if r[5] is not None else None,
            "longitude": float(r[6]) if r[6] is not None else None,
            "ip_address": r[7],
            "created_at": r[8].isoformat() if r[8] else None
        })
        
    return jsonify(cameras), 200

@cameras_bp.route("/<int:camera_id>", methods=["GET"])
@jwt_required()
def get_camera(camera_id):
    query = "SELECT id, name, location, stream_url, status, latitude, longitude, ip_address, created_at FROM cameras WHERE id = %s"
    rows = db.execute_query(query, (camera_id,), fetch=True)
    
    if not rows:
        return jsonify({"msg": "Camera not found"}), 404
        
    r = rows[0]
    camera = {
        "id": r[0],
        "name": r[1],
        "location": r[2],
        "stream_url": r[3],
        "status": r[4],
        "latitude": float(r[5]) if r[5] is not None else None,
        "longitude": float(r[6]) if r[6] is not None else None,
        "ip_address": r[7],
        "created_at": r[8].isoformat() if r[8] else None
    }
    
    return jsonify(camera), 200

@cameras_bp.route("", methods=["POST"])
@jwt_required()
@role_required("owner")
def add_camera():
    data = request.get_json() or {}
    name = data.get("name")
    location = data.get("location")
    stream_url = data.get("stream_url", "")
    status = data.get("status", "active")
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    ip_address = data.get("ip_address", "")
    
    if not name or not location:
        return jsonify({"msg": "Missing required fields (name, location)"}), 400
        
    query = """
        INSERT INTO cameras (name, location, stream_url, status, latitude, longitude, ip_address)
        VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id
    """
    params = (name, location, stream_url, status, latitude, longitude, ip_address)
    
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
    stream_url = data.get("stream_url")
    status = data.get("status")
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    ip_address = data.get("ip_address")
    
    if not name or not location:
        return jsonify({"msg": "Missing required fields (name, location)"}), 400

    query = """
        UPDATE cameras 
        SET name = %s, location = %s, stream_url = %s, status = %s, latitude = %s, longitude = %s, ip_address = %s
        WHERE id = %s
    """
    params = (name, location, stream_url, status, latitude, longitude, ip_address, camera_id)
    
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
