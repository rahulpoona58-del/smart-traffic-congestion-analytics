from functools import wraps
import json
import logging
import re
import bcrypt
from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    get_jwt_identity,
    jwt_required,
    verify_jwt_in_request,
)
from app.database import db

logger = logging.getLogger("traffic.auth")
auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def role_required(role):
    """
    Role-based Access Control Decorator.
    Users with 'owner' role have full access; others must match the requested role.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_data = get_jwt_identity()
            if isinstance(user_data, str):
                user_data = json.loads(user_data)

            user_role = user_data.get("role", "operator")
            if user_role != "owner" and user_role != role:
                return jsonify({"msg": "Forbidden: Owner privileges required"}), 403

            return fn(*args, **kwargs)
        return wrapper
    return decorator


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        logger.warning("Login failed: missing email or password.")
        return jsonify({"msg": "Missing email or password"}), 400

    email_regex = r"^[\w\.-]+@[\w\.-]+\.\w+$"
    if not re.match(email_regex, email):
        logger.warning("Login failed: invalid email format.")
        return jsonify({"msg": "Invalid email"}), 400

    try:
        query = "SELECT id, email, password_hash, name, role FROM users WHERE email = %s"
        rows = db.execute_query(query, (email,), fetch=True)
    except Exception as db_err:
        logger.error("Database error during login: %s", db_err)
        return jsonify({"msg": "Database connection error"}), 500

    if not rows:
        logger.info("Login failed: user not found.")
        return jsonify({"msg": "User not found"}), 404

    user_id, user_email, password_hash, name, role = rows[0]

    try:
        if not bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8")):
            logger.warning("Login failed: invalid password for user ID %s.", user_id)
            return jsonify({"msg": "Invalid password"}), 401
    except Exception as e:
        logger.error("Password verification error: %s", e)
        return jsonify({"msg": "Invalid password"}), 401

    identity_str = json.dumps({
        "id": user_id,
        "email": user_email,
        "name": name,
        "role": role,
    })
    access_token = create_access_token(identity=identity_str)
    logger.info("JWT issued for user ID %s (role=%s).", user_id, role)

    return jsonify({
        "access_token": access_token,
        "user": {
            "id": user_id,
            "email": user_email,
            "name": name,
            "role": role,
        },
    }), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    current_user = get_jwt_identity()
    if isinstance(current_user, str):
        current_user = json.loads(current_user)
    return jsonify({"user": current_user}), 200


@auth_bp.route("/users", methods=["GET"])
@jwt_required()
@role_required("owner")
def list_users():
    query = "SELECT id, email, name, role, created_at FROM users ORDER BY id ASC"
    rows = db.execute_query(query, fetch=True)
    users = [
        {
            "id": r[0],
            "email": r[1],
            "name": r[2],
            "role": r[3],
            "created_at": r[4].isoformat() if r[4] else None,
        }
        for r in rows
    ]
    return jsonify(users), 200


@auth_bp.route("/users", methods=["POST"])
@jwt_required()
@role_required("owner")
def create_user():
    data = request.get_json() or {}
    email = data.get("email")
    password = data.get("password")
    name = data.get("name")
    role = data.get("role", "operator")

    if not email or not password or not name:
        return jsonify({"msg": "Missing required fields (email, password, name)"}), 400

    email_regex = r"^[\w\.-]+@[\w\.-]+\.\w+$"
    if not re.match(email_regex, email):
        return jsonify({"msg": "Invalid email format"}), 400

    if role not in ("owner", "operator"):
        return jsonify({"msg": "Invalid role; must be 'owner' or 'operator'"}), 400

    if db.execute_query("SELECT id FROM users WHERE email = %s", (email,), fetch=True):
        return jsonify({"msg": "User email already registered"}), 400

    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    query = "INSERT INTO users (email, password_hash, name, role) VALUES (%s, %s, %s, %s) RETURNING id"
    try:
        rows = db.execute_query(query, (email, pw_hash, name, role), fetch=True)
        return jsonify({"msg": "User created successfully", "id": rows[0][0]}), 201
    except Exception as e:
        logger.error("Failed to create user: %s", e)
        return jsonify({"msg": "Failed to create user"}), 500


@auth_bp.route("/users/<int:user_id>", methods=["PUT"])
@jwt_required()
@role_required("owner")
def update_user(user_id):
    data = request.get_json() or {}
    email = data.get("email")
    name = data.get("name")
    role = data.get("role")
    password = data.get("password")

    rows = db.execute_query("SELECT id, password_hash FROM users WHERE id = %s", (user_id,), fetch=True)
    if not rows:
        return jsonify({"msg": "User not found"}), 404

    curr_password_hash = rows[0][1]

    if email:
        email_regex = r"^[\w\.-]+@[\w\.-]+\.\w+$"
        if not re.match(email_regex, email):
            return jsonify({"msg": "Invalid email format"}), 400
        if db.execute_query("SELECT id FROM users WHERE email = %s AND id != %s", (email, user_id), fetch=True):
            return jsonify({"msg": "User email already registered"}), 400

    if role and role not in ("owner", "operator"):
        return jsonify({"msg": "Invalid role"}), 400

    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8") if password else curr_password_hash

    query = """
        UPDATE users
        SET email = COALESCE(%s, email),
            password_hash = %s,
            name = COALESCE(%s, name),
            role = COALESCE(%s, role)
        WHERE id = %s
    """
    try:
        db.execute_non_query(query, (email, pw_hash, name, role, user_id))
        return jsonify({"msg": "User updated successfully"}), 200
    except Exception as e:
        logger.error("Failed to update user %s: %s", user_id, e)
        return jsonify({"msg": "Failed to update user"}), 500


@auth_bp.route("/users/<int:user_id>", methods=["DELETE"])
@jwt_required()
@role_required("owner")
def delete_user(user_id):
    current_user = get_jwt_identity()
    if isinstance(current_user, str):
        current_user = json.loads(current_user)
    if current_user.get("id") == user_id:
        return jsonify({"msg": "Forbidden: Cannot delete your own owner account"}), 400

    if not db.execute_query("SELECT id FROM users WHERE id = %s", (user_id,), fetch=True):
        return jsonify({"msg": "User not found"}), 404

    try:
        db.execute_non_query("DELETE FROM users WHERE id = %s", (user_id,))
        return jsonify({"msg": "User deleted successfully"}), 200
    except Exception as e:
        logger.error("Failed to delete user %s: %s", user_id, e)
        return jsonify({"msg": "Failed to delete user"}), 500
