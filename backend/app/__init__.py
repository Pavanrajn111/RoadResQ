"""RoadResQ Flask application factory."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv
from flask import Flask, request

from app.config import get_config
from app.errors import register_error_handlers
from app.extensions import db, limiter, migrate


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    load_dotenv()

    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="templates",
        static_folder="static",
    )

    cfg_class = get_config(config_name)
    app.config.from_object(cfg_class)
    if config_overrides:
        app.config.update(config_overrides)

    if app.config.get("ENV_NAME") == "production":
        required_secrets = {
            "SECRET_KEY": "dev-only-insecure-secret-change-me",
            "JWT_SECRET_KEY": "dev-only-jwt-secret-change-me",
        }
        for key, placeholder in required_secrets.items():
            value = app.config.get(key)
            normalized = str(value or "").strip().lower()
            if not normalized or normalized == placeholder or any(
                marker in normalized for marker in ("dev-only", "replace-with", "change-me", "placeholder")
            ):
                raise RuntimeError(f"{key} must be explicitly configured in production.")
        database_url = app.config.get("SQLALCHEMY_DATABASE_URI", "")
        if not database_url:
            raise RuntimeError("DATABASE_URL must be set in production.")
        if database_url.startswith("postgresql://"):
            app.config["SQLALCHEMY_DATABASE_URI"] = database_url.replace(
                "postgresql://", "postgresql+psycopg://", 1
            )
        if not app.config.get("UPLOAD_FOLDER") or not Path(app.config["UPLOAD_FOLDER"]).is_absolute():
            raise RuntimeError("UPLOAD_FOLDER must be an absolute persistent path in production.")
        public_base_url = str(app.config.get("PUBLIC_BASE_URL") or "").strip()
        parsed_public_url = urlsplit(public_base_url)
        try:
            parsed_public_url.port
        except ValueError as exc:
            raise RuntimeError("PUBLIC_BASE_URL must be a trusted HTTPS origin in production.") from exc
        if (
            parsed_public_url.scheme != "https"
            or not parsed_public_url.hostname
            or parsed_public_url.username
            or parsed_public_url.password
            or parsed_public_url.path not in {"", "/"}
            or parsed_public_url.query
            or parsed_public_url.fragment
        ):
            raise RuntimeError("PUBLIC_BASE_URL must be a trusted HTTPS origin in production.")
        if app.config.get("DEMO_PROVIDER_MODE") and not app.config.get("ALLOW_DEMO_MODE_IN_PRODUCTION"):
            raise RuntimeError(
                "DEMO_PROVIDER_MODE cannot be enabled in production without ALLOW_DEMO_MODE_IN_PRODUCTION=true."
            )

    # Ensure instance and private upload directories exist
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    if not app.config.get("TESTING"):
        upload_path = Path(app.config["UPLOAD_FOLDER"])
        upload_path.mkdir(parents=True, exist_ok=True)
        if app.config.get("ENV_NAME") == "production" and not upload_path.is_dir():
            raise RuntimeError("Configured UPLOAD_FOLDER is not a directory.")

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)

    # Import models package so Alembic sees models
    from app import models  # noqa: F401

    # Register blueprints
    from app.routes.api_v1 import api_v1_bp
    from app.routes.web import web_bp

    app.register_blueprint(web_bp)
    app.register_blueprint(api_v1_bp, url_prefix="/api/v1")

    # CSRF protection for state-changing web requests & template helpers
    from app.services.authz import get_current_user
    from app.services.csrf import get_csrf_token, validate_csrf_token
    from app.services.ui_helpers import (
        format_paise,
        format_paise_range,
        get_service_category_meta,
        get_status_meta,
        get_vehicle_type_icon,
    )

    @app.before_request
    def _enforce_web_csrf():
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not request.path.startswith("/api/"):
            validate_csrf_token()

    @app.context_processor
    def _inject_template_globals():
        from app.services.notifications import get_unread_count

        user = get_current_user()
        unread_count = get_unread_count(user.id) if user is not None else 0
        return {
            "csrf_token": get_csrf_token,
            "current_user": user,
            "unread_notification_count": unread_count,
        }

    app.jinja_env.globals["status_meta"] = get_status_meta
    app.jinja_env.globals["format_paise_range"] = format_paise_range
    app.jinja_env.globals["service_category_meta"] = get_service_category_meta
    app.jinja_env.globals["vehicle_type_icon"] = get_vehicle_type_icon
    app.add_template_filter(format_paise, name="paise")

    @app.template_filter("ist")
    def _format_ist(dt: datetime | None) -> str:
        if dt is None:
            return "—"
        utc_dt = dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
        try:
            tz = ZoneInfo(app.config.get("DISPLAY_TIMEZONE", "Asia/Kolkata"))
        except ZoneInfoNotFoundError:
            tz = timezone(timedelta(hours=5, minutes=30))
        ist_dt = utc_dt.astimezone(tz)
        return ist_dt.strftime("%d %b %Y, %I:%M %p IST")

    @app.after_request
    def _add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(self), microphone=()")
        return response

    register_error_handlers(app)

    return app
