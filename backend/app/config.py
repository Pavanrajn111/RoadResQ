"""Application configuration classes for development, testing, and production."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class BaseConfig:
    """Shared defaults across all environments."""

    ENV_NAME = "base"
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-insecure-secret-change-me")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-jwt-secret-change-me")

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Session & Cookie Security (Web)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False  # Overridden to True in ProductionConfig

    # Mobile Token Lifetimes (Stage 1)
    ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    REFRESH_TOKEN_EXPIRES = timedelta(days=14)

    # Rate Limiting (Flask-Limiter)
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True
    LOGIN_RATE_LIMIT = os.environ.get("LOGIN_RATE_LIMIT", "10 per minute")
    PASSWORD_RESET_TOKEN_MINUTES = int(os.environ.get("PASSWORD_RESET_TOKEN_MINUTES", "30"))
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_SENDER = os.environ.get("SMTP_SENDER", "")
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")

    # Domain Configuration Defaults
    PROVIDER_RESPONSE_TIMEOUT_MINUTES = int(
        os.environ.get("PROVIDER_RESPONSE_TIMEOUT_MINUTES", "10")
    )
    MAX_ACTIVE_JOBS_DEFAULT = int(os.environ.get("MAX_ACTIVE_JOBS_DEFAULT", "1"))
    ALLOW_PROVIDER_OR_ADMIN_CANCEL_AFTER_ACCEPT = True
    DEMO_PROVIDER_MODE = (
        os.environ.get("DEMO_PROVIDER_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
    )
    ALLOW_DEMO_MODE_IN_PRODUCTION = (
        os.environ.get("ALLOW_DEMO_MODE_IN_PRODUCTION", "false").strip().lower()
        in {"1", "true", "yes", "on"}
    )

    # Upload Security (Stage 3)
    UPLOAD_FOLDER = str(BASE_DIR / "uploads")
    MAX_UPLOAD_SIZE_BYTES = int(os.environ.get("MAX_UPLOAD_SIZE_BYTES", str(5 * 1024 * 1024)))
    MAX_PROVIDER_DOCUMENT_BYTES = int(
        os.environ.get("MAX_PROVIDER_DOCUMENT_BYTES", str(10 * 1024 * 1024))
    )
    MAX_CONTENT_LENGTH = max(MAX_UPLOAD_SIZE_BYTES, MAX_PROVIDER_DOCUMENT_BYTES) + 1024 * 1024
    ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

    # Timezone & Currency
    STORAGE_TIMEZONE = "UTC"
    DISPLAY_TIMEZONE = os.environ.get("DISPLAY_TIMEZONE", "Asia/Kolkata")
    CURRENCY = "INR"
    CURRENCY_UNIT = "paise"


class DevelopmentConfig(BaseConfig):
    """Local development configuration using SQLite."""

    ENV_NAME = "development"
    DEBUG = True
    DEMO_PROVIDER_MODE = (
        os.environ.get("DEMO_PROVIDER_MODE", "true").strip().lower() in {"1", "true", "yes", "on"}
    )
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'instance' / 'roadresq_dev.db').as_posix()}",
    )


class TestingConfig(BaseConfig):
    """Isolated automated test configuration."""

    ENV_NAME = "testing"
    TESTING = True
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


class ProductionConfig(BaseConfig):
    """Hosted production configuration requiring explicit environment secrets."""

    ENV_NAME = "production"
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "")
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(env_name: str | None = None) -> type[BaseConfig]:
    """Return the config class for the given environment name."""
    key = (env_name or os.environ.get("FLASK_ENV") or "development").lower()
    return CONFIG_MAP.get(key, DevelopmentConfig)
