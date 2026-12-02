import os
from datetime import timedelta
from dotenv import load_dotenv

# Load .env from project root or backend directory if present
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(_BASE_DIR, ".env"))
load_dotenv()


def _parse_cors_origins(raw_value):
    origins = [item.strip() for item in (raw_value or "").split(",") if item.strip()]
    return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]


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

    # Allowed CORS origins (comma-separated)
    CORS_ORIGINS = _parse_cors_origins(
        os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    )

    # Owner Bootstrap Credentials (override via environment variables / .env)
    OWNER_EMAIL = os.environ.get("OWNER_EMAIL", "owner@traffic.local")
    OWNER_PASSWORD = os.environ.get("OWNER_PASSWORD", "change-this-owner-password")

    # Database URL (Defaults to Docker Compose PG connection)
    DATABASE_URL = os.environ.get(
        "DATABASE_URL",
        "postgresql://postgres:postgres@db:5432/traffic",
    )

    # Redis URL & Cache TTL
    REDIS_URL = os.environ.get(
        "REDIS_URL",
        "redis://redis:6379/0",
    )
    REDIS_CACHE_TTL = int(os.environ.get("REDIS_CACHE_TTL", 5))

    # Image/Video Upload parameters
    UPLOAD_FOLDER = os.path.join(_BASE_DIR, "uploads")
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB limit for media/CSV uploads

    # Simulation Toggle & YOLOv8 Configuration
    SIMULATION_MODE = os.environ.get("SIMULATION_MODE", "True").lower() in ("true", "1", "yes")
    YOLO_MODEL_PATH = os.environ.get(
        "YOLO_MODEL_PATH",
        os.path.join(_BASE_DIR, "ai_models", "weights", "yolov8n.pt"),
    )
    YOLO_CONFIDENCE = float(os.environ.get("YOLO_CONFIDENCE", 0.25))
    YOLO_DEVICE = os.environ.get("YOLO_DEVICE", "auto")

    # Configurable PCU (Passenger Car Unit) Weights
    PCU_WEIGHTS = {
        "car": float(os.environ.get("PCU_WEIGHT_CAR", 1.0)),
        "bike": float(os.environ.get("PCU_WEIGHT_BIKE", 0.5)),
        "motorcycle": float(os.environ.get("PCU_WEIGHT_MOTORCYCLE", 0.5)),
        "rickshaw": float(os.environ.get("PCU_WEIGHT_RICKSHAW", 1.0)),
        "auto_rickshaw": float(os.environ.get("PCU_WEIGHT_RICKSHAW", 1.0)),
        "bus": float(os.environ.get("PCU_WEIGHT_BUS", 3.0)),
        "truck": float(os.environ.get("PCU_WEIGHT_TRUCK", 3.0)),
    }

    @staticmethod
    def init_app(app):
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(os.path.join(Config.UPLOAD_FOLDER, "heatmaps"), exist_ok=True)
        os.makedirs(os.path.join(_BASE_DIR, "reports"), exist_ok=True)
        os.makedirs(os.path.join(_BASE_DIR, "ai_models", "weights"), exist_ok=True)
