import os
from datetime import timedelta
from dotenv import load_dotenv

# Load .env from project root or backend directory if present
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(_BASE_DIR, ".env"))
load_dotenv()


class Config:
    # Flask Security (dev-only fallbacks; override via environment variables in production)
    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "dev-only-traffic-flask-secret-key-change-in-production",
    )

    # JWT Configuration (>= 32 bytes to satisfy HS256 key-length recommendations)
    JWT_SECRET_KEY = os.environ.get(
        "JWT_SECRET_KEY",
        "dev-only-traffic-jwt-secret-key-change-in-production-32b",
    )
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)

    # Owner Bootstrap Credentials (override via environment variables / .env)
    OWNER_EMAIL = os.environ.get("OWNER_EMAIL", "owner@traffic.local")
    OWNER_PASSWORD = os.environ.get("OWNER_PASSWORD", "change-this-owner-password")
    
    # Database URL (Defaults to Docker Compose PG connection)
    DATABASE_URL = os.environ.get(
        "DATABASE_URL", 
        "postgresql://postgres:postgres@db:5432/traffic"
    )
    
    # Redis URL
    REDIS_URL = os.environ.get(
        "REDIS_URL",
        "redis://redis:6379/0"
    )
    
    # Image/Video Upload parameters
    UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads')
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024 # 50 MB limits for video uploads
    
    # Simulation Toggle: False means it will try to use YOLO/PyTorch models
    SIMULATION_MODE = os.environ.get("SIMULATION_MODE", "True").lower() in ("true", "1", "yes")

    # Configurable PCU (Passenger Car Unit) Weights
    PCU_WEIGHTS = {
        "car": float(os.environ.get("PCU_WEIGHT_CAR", 1.0)),
        "bike": float(os.environ.get("PCU_WEIGHT_BIKE", 0.5)),
        "motorcycle": float(os.environ.get("PCU_WEIGHT_MOTORCYCLE", 0.5)),
        "rickshaw": float(os.environ.get("PCU_WEIGHT_RICKSHAW", 1.0)),
        "auto_rickshaw": float(os.environ.get("PCU_WEIGHT_RICKSHAW", 1.0)),
        "bus": float(os.environ.get("PCU_WEIGHT_BUS", 3.0)),
        "truck": float(os.environ.get("PCU_WEIGHT_TRUCK", 3.0))
    }

    @staticmethod
    def init_app(app):
        # Create uploads folder if not exists
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(os.path.join(Config.UPLOAD_FOLDER, 'heatmaps'), exist_ok=True)
        os.makedirs(os.path.join(os.getcwd(), 'reports'), exist_ok=True)
