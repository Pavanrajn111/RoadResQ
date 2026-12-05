"""Stage 2 unit and integration tests: providers, verification, categories, areas, availability, audit."""

from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError

from app.errors import AppError
from app.extensions import db
from app.models.audit import AuditLog
from app.models.provider import ProviderService, ServiceCategory
from app.models.user import User
from app.services.auth_service import hash_password, issue_token_pair, register_user
from app.services.validators import (
    validate_pin_code,
    validate_provider_service_payload,
)


def _auth_header(user: User) -> dict[str, str]:
    pair = issue_token_pair(user)
    return {"Authorization": f"Bearer {pair['access_token']}"}


# ---------------------------------------------------------------------------
# Unit Tests
# ---------------------------------------------------------------------------


def test_pin_code_validator():
    assert validate_pin_code("560038") == "560038"
    for bad in ["056001", "56003", "5600381", "56A038", ""]:
        with pytest.raises(AppError) as exc:
            validate_pin_code(bad)
        assert exc.value.status_code == 422


def test_provider_service_paise_validator():
    ok = validate_provider_service_payload(
        {"category_id": 1, "indicative_min_price": 25000, "indicative_max_price": 50000}
    )
    assert ok["indicative_min_price"] == 25000

    with pytest.raises(AppError):
        validate_provider_service_payload(
            {"category_id": 1, "indicative_min_price": -100, "indicative_max_price": 50000}
        )

    with pytest.raises(AppError):
        validate_provider_service_payload(
            {"category_id": 1, "indicative_min_price": 60000, "indicative_max_price": 50000}
        )


def test_provider_service_check_constraint_enforced(app):
    with app.app_context():
        prov_user = register_user(
            name="Prov", email="pcheck@example.com", phone="9000000001", password="Password123!", role="PROVIDER"
        )
        cat = ServiceCategory(name="Towing", description="Tow", requires_quotation=True)
        db.session.add(cat)
        db.session.flush()

        from app.models.provider import ProviderProfile

        prof = ProviderProfile(user_id=prov_user.id, business_name="Tow Co", address="Bengaluru")
        db.session.add(prof)
        db.session.flush()

        bad_svc = ProviderService(
            provider_id=prof.id,
            category_id=cat.id,
            indicative_min_price=50000,
            indicative_max_price=10000,  # violates CHECK max >= min
        )
        db.session.add(bad_svc)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


# ---------------------------------------------------------------------------
# Integration Tests
# ---------------------------------------------------------------------------


def test_provider_onboarding_verification_services_areas_and_audit(app, client):
    with app.app_context():
        cust = register_user(
            name="Cust", email="cust2@example.com", phone="9000000010", password="Password123!", role="CUSTOMER"
        )
        prov = register_user(
            name="Prov", email="prov2@example.com", phone="9000000011", password="Password123!", role="PROVIDER"
        )
        admin = User(
            name="Admin",
            email="admin2@example.com",
            phone="9000000012",
            password_hash=hash_password("Password123!"),
            role="ADMIN",
            account_status="ACTIVE",
        )
        db.session.add(admin)
        db.session.commit()

        cust_h = _auth_header(cust)
        prov_h = _auth_header(prov)
        admin_h = _auth_header(admin)

    # Customer cannot create categories or access admin verification (403)
    assert (
        client.post(
            "/api/v1/admin/categories",
            headers=cust_h,
            json={"name": "Towing", "requires_quotation": True},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/admin/providers/pending", headers=cust_h).status_code == 403

    # Admin creates categories
    c1 = client.post(
        "/api/v1/admin/categories",
        headers=admin_h,
        json={"name": "Towing", "description": "Tow vehicle", "requires_quotation": True},
    )
    assert c1.status_code == 201
    cat_id = c1.get_json()["id"]
    assert c1.get_json()["requires_quotation"] is True

    # Provider submits profile -> starts as PENDING_VERIFICATION
    reg = client.post(
        "/api/v1/providers/register",
        headers=prov_h,
        json={"business_name": "Koramangala Rescue", "address": "80 Feet Road, Koramangala"},
    )
    assert reg.status_code == 201
    provider_id = reg.get_json()["id"]
    assert reg.get_json()["verification_status"] == "PENDING_VERIFICATION"
    assert reg.get_json()["availability_status"] == "OFFLINE"

    # Unapproved provider cannot become AVAILABLE or add services/areas
    assert (
        client.put(
            "/api/v1/providers/me/availability",
            headers=prov_h,
            json={"availability_status": "AVAILABLE"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/providers/me/services",
            headers=prov_h,
            json={"category_id": cat_id, "indicative_min_price": 50000, "indicative_max_price": 120000},
        ).status_code
        == 403
    )

    # Admin sees provider in pending queue & approves
    pending = client.get("/api/v1/admin/providers/pending", headers=admin_h)
    assert pending.status_code == 200
    assert len(pending.get_json()["items"]) == 1

    approved = client.post(
        f"/api/v1/admin/providers/{provider_id}/decision",
        headers=admin_h,
        json={"decision": "APPROVE", "note": "Verified workshop"},
    )
    assert approved.status_code == 200
    assert approved.get_json()["verification_status"] == "APPROVED"

    # Now approved provider can add service, PIN area, and set AVAILABLE
    svc = client.post(
        "/api/v1/providers/me/services",
        headers=prov_h,
        json={"category_id": cat_id, "indicative_min_price": 50000, "indicative_max_price": 120000},
    )
    assert svc.status_code == 201
    svc_id = svc.get_json()["id"]

    area = client.post(
        "/api/v1/providers/me/areas",
        headers=prov_h,
        json={"pin_code": "560034", "locality": "Koramangala"},
    )
    assert area.status_code == 201
    area_id = area.get_json()["id"]

    avail = client.put(
        "/api/v1/providers/me/availability",
        headers=prov_h,
        json={"availability_status": "AVAILABLE"},
    )
    assert avail.status_code == 200
    assert avail.get_json()["availability_status"] == "AVAILABLE"

    # Soft deactivate service & area
    assert client.delete(f"/api/v1/providers/me/services/{svc_id}", headers=prov_h).status_code == 200
    assert client.delete(f"/api/v1/providers/me/areas/{area_id}", headers=prov_h).status_code == 200
    assert len(client.get("/api/v1/providers/me/services", headers=prov_h).get_json()["items"]) == 0
    assert len(client.get("/api/v1/providers/me/areas", headers=prov_h).get_json()["items"]) == 0

    # Admin suspends provider -> forced OFFLINE & audit logged
    susp = client.post(
        f"/api/v1/admin/providers/{provider_id}/decision",
        headers=admin_h,
        json={"decision": "SUSPEND", "note": "Policy check"},
    )
    assert susp.status_code == 200
    assert susp.get_json()["verification_status"] == "SUSPENDED"
    assert susp.get_json()["availability_status"] == "OFFLINE"

    audit = client.get("/api/v1/admin/audit", headers=admin_h)
    assert audit.status_code == 200
    actions = [item["action"] for item in audit.get_json()["items"]]
    assert "CATEGORY_CREATED" in actions
    assert "PROVIDER_APPROVE" in actions
    assert "PROVIDER_SUSPEND" in actions
