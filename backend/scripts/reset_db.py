"""Development database reset script (Stage 0 skeleton).

Refuses to run when FLASK_ENV=production or ENV_NAME=production.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.extensions import db


def reset_db() -> None:
    env = os.environ.get("FLASK_ENV", "development").lower()
    if env == "production":
        raise SystemExit("REFUSED: reset_db.py cannot run against production.")

    app = create_app(env)
    if app.config.get("ENV_NAME") == "production":
        raise SystemExit("REFUSED: reset_db.py cannot run against production.")

    with app.app_context():
        db.drop_all()
        db.create_all()
        print(f"Stage 0 reset_db skeleton complete for env={app.config.get('ENV_NAME')}.")


if __name__ == "__main__":
    reset_db()
