"""Stage U1 tests: self-hosted assets, theme/UI helpers, base layout, /dev/styleguide."""

from __future__ import annotations

from app import create_app
from app.extensions import db
from app.services.ui_helpers import (
    format_paise,
    format_paise_range,
    get_service_category_meta,
    get_status_meta,
    get_vehicle_type_icon,
)


def test_ui_helpers_status_meta_and_currency_formatting():
    for status in [
        "PENDING",
        "ACCEPTED",
        "ON_THE_WAY",
        "WORK_STARTED",
        "COMPLETED",
        "CANCELLED",
        "OFFERED",
        "REJECTED",
        "NO_RESPONSE",
        "PENDING_VERIFICATION",
        "APPROVED",
        "SUSPENDED",
        "AVAILABLE",
        "OFFLINE",
        "BUSY",
        "PROPOSED",
        "DECLINED",
        "SUPERSEDED",
    ]:
        meta = get_status_meta(status)
        assert meta["label"]
        assert meta["icon"].startswith("bi-")
        assert meta["variant"] in {"success", "info", "warning", "danger", "neutral"}

    assert format_paise(25000) == "₹250"
    assert format_paise(25050) == "₹250.50"
    assert format_paise(None) == "—"
    assert format_paise_range(25000, 50000) == "Estimate ₹250–₹500"

    assert get_service_category_meta("Puncture Repair")["icon"] == "bi-disc-fill"
    assert get_service_category_meta("Battery Assistance")["icon"] == "bi-battery-charging"
    assert get_service_category_meta("Mechanic")["icon"] == "bi-tools"
    assert get_service_category_meta("Towing")["icon"] == "bi-truck"
    assert get_service_category_meta("Emergency Fuel")["icon"] == "bi-fuel-pump-fill"
    assert get_service_category_meta("Custom Admin Category")["icon"] == "bi-gear-wide-connected"

    assert get_vehicle_type_icon("TWO_WHEELER") == "bi-scooter"
    assert get_vehicle_type_icon("FOUR_WHEELER") == "bi-car-front-fill"


def test_self_hosted_assets_served_and_no_cdn_in_html(client):
    html = client.get("/").get_data(as_text=True)
    assert "cdn.jsdelivr.net" not in html
    assert "/static/vendor/bootstrap/css/bootstrap.min.css" in html
    assert "/static/vendor/bootstrap-icons/font/bootstrap-icons.min.css" in html
    assert "/static/vendor/bootstrap/js/bootstrap.bundle.min.js" in html
    assert "/static/js/app.js" in html
    assert 'id="rrThemeToggle"' in html
    assert 'id="rrSafetyModal"' in html
    assert 'id="rrConfirmModal"' in html
    assert 'id="rrToastContainer"' in html

    for asset in [
        "/static/vendor/bootstrap/css/bootstrap.min.css",
        "/static/vendor/bootstrap/js/bootstrap.bundle.min.js",
        "/static/vendor/bootstrap-icons/font/bootstrap-icons.min.css",
        "/static/vendor/bootstrap-icons/font/fonts/bootstrap-icons.woff2",
        "/static/css/theme.css",
        "/static/js/app.js",
    ]:
        resp = client.get(asset)
        assert resp.status_code == 200, f"Missing self-hosted asset: {asset}"


def test_dev_styleguide_only_enabled_in_development(client):
    # TestingConfig has ENV_NAME='testing', DEBUG=False -> must return 404
    assert client.get("/dev/styleguide").status_code == 404

    dev_app = create_app(
        "testing",
        config_overrides={"ENV_NAME": "development", "DEBUG": True},
    )
    with dev_app.app_context():
        db.create_all()
        dev_client = dev_app.test_client()
        resp = dev_client.get("/dev/styleguide")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "RoadResQ Design System Styleguide" in body
        assert "Status Chips" in body
        db.session.remove()
        db.drop_all()
