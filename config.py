"""
MediCore configuration.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

_env_file = BASE_DIR / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())


def _is_production():
    env = os.environ.get("APP_ENV", "").strip().lower()
    flask_env = os.environ.get("FLASK_ENV", "").strip().lower()
    return env in {"production", "prod"} or flask_env == "production"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"

    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH", str(BASE_DIR / "database" / "medicore.db")
    )

    WTF_CSRF_ENABLED = os.environ.get("WTF_CSRF_ENABLED", "1") == "1"
    WTF_CSRF_TIME_LIMIT = 60 * 60 * 8

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8

    # Local training mode controls intentionally vulnerable behavior.
    TRAINING_MODE = os.environ.get("TRAINING_MODE", "1") == "1"
    PRODUCTION = _is_production()
    VULNERABILITIES_ENABLED = TRAINING_MODE and not PRODUCTION

    # Guard: never run vulnerable mode in production.
    if PRODUCTION and TRAINING_MODE:
        raise RuntimeError(
            "Refusing to start: intentional vulnerabilities cannot be enabled in production."
        )