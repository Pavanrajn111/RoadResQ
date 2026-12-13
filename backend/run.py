"""Local development entry point for RoadResQ."""

from pathlib import Path

from flask_migrate import upgrade

from app import create_app

app = create_app()

if __name__ == "__main__":
    if app.config.get("ENV_NAME") == "development" and (Path(__file__).resolve().parent / "migrations").is_dir():
        with app.app_context():
            upgrade()
            if app.config.get("DEMO_PROVIDER_MODE"):
                from app.services.demo_providers import ensure_demo_providers

                ensure_demo_providers()
    app.run(host="127.0.0.1", port=5000, debug=True)
