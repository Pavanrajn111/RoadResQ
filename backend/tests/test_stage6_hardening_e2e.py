"""Stage 6 hardening tests: security headers, IST filter, accessibility, seed idempotency, reset_db guard."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app import create_app
from app.extensions import db
from app.models.complaint import Complaint
from app.models.provider import ProviderProfile, ServiceCategory
from app.models.request import Vehicle
from app.models.user import User
from scripts.reset_db import reset_db
from scripts.seed import seed_data


def test_security_headers_present_on_web_and_api(client):
    for path in ["/", "/api/v1/health"]:
        resp = client.get(path)
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
        assert "geolocation=(self)" in (resp.headers.get("Permissions-Policy") or "")


def test_accessibility_skip_link_and_safety_notice(client):
    html = client.get("/").get_data(as_text=True)
    assert "Skip to main content" in html
    assert 'id="main-content"' in html
    assert "not an emergency service" in html.lower()


def test_ist_template_filter(app):
    # 12:00 UTC == 05:30 PM IST
    utc_dt = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
    ist_fn = app.jinja_env.filters["ist"]
    formatted = ist_fn(utc_dt)
    assert "05:30 PM IST" in formatted
    assert ist_fn(None) == "—"


def test_seed_data_is_idempotent_with_bengaluru_demo_records(app):
    with app.app_context():
        seed_data()
        seed_data()  # second run must not duplicate

        assert db.session.query(User).count() == 7
        assert db.session.query(ServiceCategory).count() == 5
        assert db.session.query(ProviderProfile).count() == 4
        assert db.session.query(Vehicle).count() == 3
        assert db.session.query(Complaint).filter_by(subject="Arrival time follow-up").count() == 1

        approved = (
            db.session.query(ProviderProfile)
            .filter(ProviderProfile.verification_status == "APPROVED")
            .count()
        )
        pending = (
            db.session.query(ProviderProfile)
            .filter(ProviderProfile.verification_status == "PENDING_VERIFICATION")
            .count()
        )
        assert approved == 3
        assert pending == 1


def test_reset_db_refuses_production(monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "production")
    with pytest.raises(SystemExit) as exc:
        reset_db()
    assert "REFUSED" in str(exc.value)


def test_production_requires_trusted_https_public_origin(tmp_path):
    with pytest.raises(RuntimeError, match="PUBLIC_BASE_URL"):
        create_app(
            "production",
            {
                "SECRET_KEY": "test-secret",
                "JWT_SECRET_KEY": "test-jwt-secret",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///roadresq-test.db",
                "UPLOAD_FOLDER": str(tmp_path),
                "PUBLIC_BASE_URL": "http://attacker.example",
                "TESTING": True,
            },
        )
