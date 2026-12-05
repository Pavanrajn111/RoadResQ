"""Stage U2 tests: landing page, provider info, enhanced auth forms, searchable help, HTML error pages."""

from __future__ import annotations

from app.extensions import db
from app.models.provider import ServiceCategory
from app.services.auth_service import register_user


def test_landing_page_shows_dynamic_categories_and_honest_scope(app, client):
    with app.app_context():
        db.session.add(ServiceCategory(name="Towing", description="Tow truck", requires_quotation=True))
        db.session.add(ServiceCategory(name="Puncture Repair", description="Tyre fix", requires_quotation=False))
        db.session.commit()

    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Structured Roadside Assistance with Verified Local Providers" in html
    assert "Towing" in html
    assert "Puncture Repair" in html
    assert "What RoadResQ Does" in html
    assert "What RoadResQ Does Not Do" in html
    assert "Request Assistance" in html
    assert "Join as Provider" in html


def test_provider_info_and_register_role_preselection(client):
    info = client.get("/providers/info")
    assert info.status_code == 200
    assert "/register?role=PROVIDER" in info.get_data(as_text=True)

    reg = client.get("/register?role=PROVIDER")
    assert reg.status_code == 200
    html = reg.get_data(as_text=True)
    assert 'id="roleProvider"' in html
    assert "rr-toggle-pw" in html


def test_help_page_has_searchable_faq_and_full_safety_notice(client):
    resp = client.get("/help")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'id="faqSearch"' in html
    assert "not</strong> an emergency service" in html.lower()


def test_custom_html_403_and_404_pages_while_api_remains_json(app, client):
    # Browser 404 -> HTML error page
    html_404 = client.get("/nonexistent-web-page")
    assert html_404.status_code == 404
    assert "404 — Page Not Found" in html_404.get_data(as_text=True)

    # API 404 -> JSON error envelope
    api_404 = client.get("/api/v1/nonexistent-api-endpoint")
    assert api_404.status_code == 404
    assert api_404.get_json()["error"]["code"] == "NOT_FOUND"

    # Browser 403 -> HTML error page
    with app.app_context():
        register_user(name="Cust", email="u2cust@example.com", phone="9000000091", password="Password123!")
    client.post("/login", data={"email": "u2cust@example.com", "password": "Password123!"})
    html_403 = client.get("/admin/dashboard")
    assert html_403.status_code == 403
    assert "403 — Access Denied" in html_403.get_data(as_text=True)
