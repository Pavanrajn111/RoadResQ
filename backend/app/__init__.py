"""RoadResQ Flask application factory."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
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

    if app.config.get("ENV_NAME") == "production" and not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("DATABASE_URL must be set in production.")

    # Ensure instance and private upload directories exist
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    if not app.config.get("TESTING"):
        Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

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
    from app.services.ui_helpers import format_paise, format_paise_range, get_status_meta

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
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=()")
        return response

    register_error_handlers(app)

    return app
