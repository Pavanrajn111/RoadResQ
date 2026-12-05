"""Shared pytest fixtures for RoadResQ backend tests."""

from __future__ import annotations

import pytest

from app import create_app
from app.extensions import db


@pytest.fixture()
def app(tmp_path):
    """Create an isolated Flask app using in-memory SQLite and a temp upload folder."""
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    application = create_app(
        "testing",
        config_overrides={"UPLOAD_FOLDER": str(upload_dir)},
    )
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Return a Flask test client."""
    return app.test_client()
