"""RoadResQ Flask application factory."""

from __future__ import annotations

from pathlib import Path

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

    @app.before_request
    def _enforce_web_csrf():
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not request.path.startswith("/api/"):
            validate_csrf_token()

    @app.context_processor
    def _inject_template_globals():
        return {
            "csrf_token": get_csrf_token,
            "current_user": get_current_user(),
        }

    register_error_handlers(app)

    return app
