import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
_DEV_SECRET = "pappu-singhara-dev-secret-change-in-prod"


class Config:
    """Base and production-ready configuration for Pappu Singhara Shop."""
    ENV = os.environ.get("FLASK_ENV", "development")
    DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    SECRET_KEY = os.environ.get("SECRET_KEY", _DEV_SECRET)

    if ENV == "production" and (not SECRET_KEY or SECRET_KEY == _DEV_SECRET):
        raise RuntimeError(
            "SECRET_KEY environment variable must be set to a strong random value in production."
        )

    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH", os.path.join(BASE_DIR, "instance", "foodiehub.db")
    )
    UPLOAD_FOLDER = os.environ.get(
        "UPLOAD_FOLDER", os.path.join(BASE_DIR, "static", "uploads", "foods")
    )
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB max upload size
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Session & Cookie Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    _secure_env = os.environ.get("SESSION_COOKIE_SECURE")
    SESSION_COOKIE_SECURE = (
        _secure_env.lower() == "true" if _secure_env is not None else (ENV == "production")
    )
    PREFERRED_URL_SCHEME = "https" if SESSION_COOKIE_SECURE else "http"
