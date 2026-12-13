"""Safely remove demo requests and demo provider accounts without touching real data."""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.services.demo_providers import reset_demo_data  # noqa: E402


def main() -> None:
    if os.environ.get("FLASK_ENV") == "production" and os.environ.get("ALLOW_DEMO_MODE_IN_PRODUCTION", "").lower() not in {"1", "true", "yes", "on"}:
        raise SystemExit("REFUSED: reset_demo.py cannot run in production without ALLOW_DEMO_MODE_IN_PRODUCTION=true.")
    app = create_app()
    with app.app_context():
        counts = reset_demo_data()
        print(
            f"Demo data reset complete: {counts['deleted_demo_requests']} demo request(s), "
            f"{counts['deleted_demo_providers']} demo provider(s) removed."
        )


if __name__ == "__main__":
    main()
