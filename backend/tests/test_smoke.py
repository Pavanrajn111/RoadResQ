"""Stage 0 smoke tests: app factory, health endpoints, error envelope, and SQLite FK pragma."""

from __future__ import annotations

from sqlalchemy import text

from app.errors import AppError
from app.extensions import db


def test_web_index_renders_safety_notice_and_manifest(client):
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "RoadResQ" in body
    assert "not" in body and "emergency service" in body
    assert "manifest.webmanifest" in body


def test_web_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok", "service": "roadresq-web"}


def test_api_v1_health(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok", "service": "roadresq-api", "version": "v1"}


def test_api_v1_not_found_returns_standard_error_shape(client):
    resp = client.get("/api/v1/does-not-exist")
    assert resp.status_code == 404
    data = resp.get_json()
    assert set(data.keys()) == {"error"}
    assert set(data["error"].keys()) == {"code", "message", "fields"}
    assert data["error"]["code"] == "NOT_FOUND"
    assert isinstance(data["error"]["fields"], dict)


def test_app_error_handler_returns_standard_error_shape(app, client):
    @app.get("/api/v1/_test-error")
    def _trigger_error():
        raise AppError(
            code="VALIDATION_ERROR",
            message="Invalid input",
            status_code=422,
            fields={"pin_code": ["Must be 6 digits"]},
        )

    resp = client.get("/api/v1/_test-error")
    assert resp.status_code == 422
    assert resp.get_json() == {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": "Invalid input",
            "fields": {"pin_code": ["Must be 6 digits"]},
        }
    }


def test_sqlite_foreign_keys_pragma_is_enabled(app):
    with app.app_context():
        result = db.session.execute(text("PRAGMA foreign_keys;")).scalar()
        assert result == 1
