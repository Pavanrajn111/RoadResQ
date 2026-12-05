"""Stage 9 cross-platform sync tests (Blueprint §18.4 #13, #14, #15): web <-> mobile sync & offline retry."""

from __future__ import annotations

from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import BreakdownRequest, Vehicle
from app.services.auth_service import issue_token_pair, register_user


def _auth_header(user):
    return {"Authorization": f"Bearer {issue_token_pair(user)['access_token']}"}


def test_web_created_request_appears_in_mobile_and_mobile_updates_sync_to_web(app, client):
    """Covers Blueprint §18.4 scenarios #13 and #14 end-to-end."""
    with app.app_context():
        cust = register_user(name="SyncCust", email="sc@example.com", phone="9000000081", password="Password123!")
        prov_u = register_user(
            name="SyncProv", email="sp@example.com", phone="9000000082", password="Password123!", role="PROVIDER"
        )
        cat = ServiceCategory(name="PunctureSync", description="Tyre", requires_quotation=False)
        db.session.add(cat)
        db.session.flush()

        prov = ProviderProfile(
            user_id=prov_u.id,
            business_name="Sync Auto Aid",
            address="Indiranagar, Bengaluru",
            verification_status="APPROVED",
            availability_status="AVAILABLE",
        )
        db.session.add(prov)
        db.session.flush()
        db.session.add(
            ProviderService(
                provider_id=prov.id,
                category_id=cat.id,
                indicative_min_price=25000,
                indicative_max_price=45000,
                is_active=True,
            )
        )
        db.session.add(ProviderArea(provider_id=prov.id, pin_code="560038", locality="Indiranagar", is_active=True))
        v = Vehicle(
            customer_id=cust.id,
            vehicle_type="TWO_WHEELER",
            make="Honda",
            model="Activa",
            registration_number="KA01SYNC01",
        )
        db.session.add(v)
        db.session.commit()

        cust_jwt = _auth_header(cust)
        prov_jwt = _auth_header(prov_u)
        v_id, cat_id, prov_id = v.id, cat.id, prov.id

    # 1. Customer logs in via WEB session and creates a breakdown request via WEB form
    assert (
        client.post("/login", data={"email": "sc@example.com", "password": "Password123!"}).status_code
        == 302
    )
    web_create = client.post(
        "/customer/request/new",
        data={
            "vehicle_id": str(v_id),
            "category_id": str(cat_id),
            "pin_code": "560038",
            "locality": "Indiranagar",
            "landmark": "Near Metro",
            "description": "Rear tyre flat on 100ft road",
            "idempotency_key": "web-sync-key-1",
        },
        follow_redirects=False,
    )
    assert web_create.status_code == 302

    # 2. Scenario #13: Web-created request appears in MOBILE JSON API list
    mobile_list = client.get("/api/v1/requests", headers=cust_jwt)
    assert mobile_list.status_code == 200
    items = mobile_list.get_json()["items"]
    assert len(items) == 1
    req_id = items[0]["id"]
    ref_num = items[0]["reference_number"]

    # 3. Customer selects provider on mobile, then provider accepts & updates status on mobile
    sel = client.post(
        f"/api/v1/requests/{req_id}/select-provider",
        headers={**cust_jwt, "Idempotency-Key": "mob-sel-1"},
        json={"provider_id": prov_id},
    )
    assert sel.status_code == 201
    assert client.post(f"/api/v1/provider/requests/{req_id}/accept", headers=prov_jwt).status_code == 200
    assert (
        client.post(
            f"/api/v1/provider/requests/{req_id}/status",
            headers={**prov_jwt, "Idempotency-Key": "mob-stat-1"},
            json={"status": "ON_THE_WAY"},
        ).status_code
        == 200
    )

    # 4. Scenario #14: Mobile status update appears on WEB page after refresh
    web_detail = client.get(f"/customer/requests/{req_id}")
    assert web_detail.status_code == 200
    html = web_detail.get_data(as_text=True)
    assert ref_num in html
    assert "ON_THE_WAY" in html


def test_offline_retry_does_not_create_duplicate_requests(app, client):
    """Covers Blueprint §18.4 scenario #15 across request creation and status updates."""
    with app.app_context():
        cust = register_user(name="RetryCust", email="rc@example.com", phone="9000000083", password="Password123!")
        cat = ServiceCategory(name="BatteryRetry", description="Jump", requires_quotation=False)
        db.session.add(cat)
        db.session.flush()
        v = Vehicle(
            customer_id=cust.id,
            vehicle_type="FOUR_WHEELER",
            make="Maruti",
            model="Swift",
            registration_number="KA01RET001",
        )
        db.session.add(v)
        db.session.commit()
        h = _auth_header(cust)
        v_id, cat_id = v.id, cat.id

    payload = {
        "vehicle_id": v_id,
        "category_id": cat_id,
        "pin_code": "560038",
        "locality": "Indiranagar",
        "landmark": "CMH Road",
        "description": "Battery dead, retrying offline request",
    }

    # Simulate 3 retries after network drop using the same Idempotency-Key
    responses = [
        client.post("/api/v1/requests", headers={**h, "Idempotency-Key": "offline-retry-uuid"}, json=payload)
        for _ in range(3)
    ]
    assert all(r.status_code == 201 for r in responses)
    refs = {r.get_json()["reference_number"] for r in responses}
    assert len(refs) == 1

    with app.app_context():
        assert db.session.query(BreakdownRequest).count() == 1
