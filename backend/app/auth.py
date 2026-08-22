from functools import wraps
from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token, 
    get_jwt_identity, 
    jwt_required, 
    verify_jwt_in_request
)
import re
import bcrypt
from app.database import db

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

def role_required(role):
    """
    Role-based Access Control Decorator.
    If the user has 'owner' privileges, they automatically bypass constraints.
    Otherwise, they must have the exact requested role.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_data = get_jwt_identity()
            if isinstance(user_data, str):
                import json
                user_data = json.loads(user_data)
            
            user_role = user_data.get("role", "operator")
            
            # Owner bypasses everything. Otherwise check match.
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
        print("[AUTH] Login failed: Missing email or password.")
        return jsonify({"msg": "Missing email or password"}), 400

    # 1. Validate email format
    email_regex = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    if not re.match(email_regex, email):
        print(f"[AUTH] Login failed: Invalid email format ({email}).")
        return jsonify({"msg": "Invalid email"}), 400

    # 2. Fetch user from database
    print(f"[AUTH] Connecting to database to fetch user details for email: {email}...")
    try:
        query = "SELECT id, email, password_hash, name, role FROM users WHERE email = %s"
        print(f"[AUTH] Looking up user in database: query='{query}' email='{email}'")
        rows = db.execute_query(query, (email,), fetch=True)
    except Exception as db_err:
        print(f"[AUTH] Database connection or query error during login: {db_err}")
        return jsonify({"msg": f"Database connection error: {str(db_err)}"}), 500

    if not rows:
        print(f"[AUTH] User lookup failed: User not found with email {email}.")
        return jsonify({"msg": "User not found"}), 404

    user_id, user_email, password_hash, name, role = rows[0]
    print(f"[AUTH] User lookup succeeded: Found user {name} with role {role} and ID {user_id}.")

    # 3. Validate password using bcrypt
    print("[AUTH] Verifying password using bcrypt checkpw...")
    try:
        password_bytes = password.encode('utf-8')
        hash_bytes = password_hash.encode('utf-8')
        
        if not bcrypt.checkpw(password_bytes, hash_bytes):
            print(f"[AUTH] Password verification failed: Invalid password for user {email}.")
            return jsonify({"msg": "Invalid password"}), 401
    except Exception as e:
        print(f"[AUTH] Bcrypt validation error: {e}")
        return jsonify({"msg": "Invalid password"}), 401

    print("[AUTH] Password verification succeeded!")

    # Create token containing essential profile data
    print(f"[AUTH] Generating signed JWT access token for user {email}...")
    import json
    identity_str = json.dumps({
        "id": user_id,
        "email": user_email,
        "name": name,
        "role": role
    })
    access_token = create_access_token(identity=identity_str)
    print(f"[AUTH] JWT access token successfully generated for user {email}.")

    return jsonify({
        "access_token": access_token,
        "user": {
            "id": user_id,
            "email": user_email,
            "name": name,
            "role": role
        }
    }), 200

@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    current_user = get_jwt_identity()
    if isinstance(current_user, str):
        import json
        current_user = json.loads(current_user)
    return jsonify({"user": current_user}), 200

@auth_bp.route("/users", methods=["GET"])
@jwt_required()
@role_required("owner")
def list_users():
    query = "SELECT id, email, name, role, created_at FROM users ORDER BY id ASC"
    rows = db.execute_query(query, fetch=True)
    users = []
    for r in rows:
        users.append({
            "id": r[0],
            "email": r[1],
            "name": r[2],
            "role": r[3],
            "created_at": r[4].isoformat() if r[4] else None
        })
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
        
    # Validate email format
    email_regex = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    if not re.match(email_regex, email):
        return jsonify({"msg": "Invalid email format"}), 400
        
    # Check if email already exists
    check_query = "SELECT id FROM users WHERE email = %s"
    if db.execute_query(check_query, (email,), fetch=True):
        return jsonify({"msg": "User email already registered"}), 400
        
    # Hash password using bcrypt
    pw_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    query = "INSERT INTO users (email, password_hash, name, role) VALUES (%s, %s, %s, %s) RETURNING id"
    try:
        rows = db.execute_query(query, (email, pw_hash, name, role), fetch=True)
        new_id = rows[0][0]
        return jsonify({"msg": "User created successfully", "id": new_id}), 201
    except Exception as e:
        return jsonify({"msg": f"Failed to create user: {str(e)}"}), 500

@auth_bp.route("/users/<int:user_id>", methods=["PUT"])
@jwt_required()
@role_required("owner")
def update_user(user_id):
    data = request.get_json() or {}
    email = data.get("email")
    name = data.get("name")
    role = data.get("role")
    password = data.get("password")
    
    # Check if user exists
    check_query = "SELECT id, password_hash FROM users WHERE id = %s"
    rows = db.execute_query(check_query, (user_id,), fetch=True)
    if not rows:
        return jsonify({"msg": "User not found"}), 404
        
    curr_password_hash = rows[0][1]
    
    # If email changes, check uniqueness
    if email:
        email_regex = r'^[\w\.-]+@[\w\.-]+\.\w+$'
        if not re.match(email_regex, email):
            return jsonify({"msg": "Invalid email format"}), 400
        dup_query = "SELECT id FROM users WHERE email = %s AND id != %s"
        if db.execute_query(dup_query, (email, user_id), fetch=True):
            return jsonify({"msg": "User email already registered"}), 400
            
    # Hash password if provided
    if password:
        pw_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    else:
        pw_hash = curr_password_hash
        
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
        return jsonify({"msg": f"Failed to update user: {str(e)}"}), 500

@auth_bp.route("/users/<int:user_id>", methods=["DELETE"])
@jwt_required()
@role_required("owner")
def delete_user(user_id):
    # Prevent self-deletion
    current_user = get_jwt_identity()
    if isinstance(current_user, str):
        import json
        current_user = json.loads(current_user)
    if current_user.get("id") == user_id:
        return jsonify({"msg": "Forbidden: Cannot delete your own owner account"}), 400
        
    # Check if user exists
    check_query = "SELECT id FROM users WHERE id = %s"
    if not db.execute_query(check_query, (user_id,), fetch=True):
        return jsonify({"msg": "User not found"}), 404
        
    query = "DELETE FROM users WHERE id = %s"
    try:
        db.execute_non_query(query, (user_id,))
        return jsonify({"msg": "User deleted successfully"}), 200
    except Exception as e:
        return jsonify({"msg": f"Failed to delete user: {str(e)}"}), 500
