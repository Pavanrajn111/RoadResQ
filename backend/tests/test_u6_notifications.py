"""Stage U6 tests: in-app notifications, transactional creation, ownership (404), mark read/all, web UI."""

from __future__ import annotations

from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import Vehicle
from app.services.auth_service import issue_token_pair, register_user


def _auth(user):
    return {"Authorization": f"Bearer {issue_token_pair(user)['access_token']}"}


def test_notifications_lifecycle_and_ownership(app, client):
    with app.app_context():
        cust = register_user(name="U6Cust", email="u6c@example.com", phone="9000000061", password="Password123!")
        prov_u = register_user(name="U6Prov", email="u6p@example.com", phone="9000000062", password="Password123!", role="PROVIDER")
        other = register_user(name="U6Other", email="u6o@example.com", phone="9000000063", password="Password123!")
        cat = ServiceCategory(name="BatteryU6", description="Jump", requires_quotation=False)
        db.session.add(cat)
        db.session.flush()
        prov = ProviderProfile(
            user_id=prov_u.id,
            business_name="U6 Battery Aid",
            address="Indiranagar",
            verification_status="APPROVED",
            availability_status="AVAILABLE",
        )
        db.session.add(prov)
        db.session.flush()
        db.session.add(ProviderService(provider_id=prov.id, category_id=cat.id, indicative_min_price=20000, indicative_max_price=40000, is_active=True))
        db.session.add(ProviderArea(provider_id=prov.id, pin_code="560038", locality="Indiranagar", is_active=True))
        v = Vehicle(customer_id=cust.id, vehicle_type="TWO_WHEELER", make="Honda", model="Activa", registration_number="KA01U601")
        db.session.add(v)
        db.session.commit()

        ch, ph, oh = _auth(cust), _auth(prov_u), _auth(other)
        req_id = client.post(
            "/api/v1/requests",
            headers=ch,
            json={"vehicle_id": v.id, "category_id": cat.id, "pin_code": "560038", "locality": "Indiranagar", "landmark": "Metro", "description": "Battery dead"},
        ).get_json()["id"]
        prov_id = prov.id

    # 1. Selecting provider notifies provider
    assert client.post(f"/api/v1/requests/{req_id}/select-provider", headers=ch, json={"provider_id": prov_id}).status_code == 201
    p_notifs = client.get("/api/v1/notifications", headers=ph).get_json()["items"]
    assert any(n["event_type"] == "PROVIDER_SELECTED" for n in p_notifs)

    # 2. Ownership check: other user cannot mark provider's notification read (404)
    p_notif_id = p_notifs[0]["id"]
    assert client.post(f"/api/v1/notifications/{p_notif_id}/read", headers=oh).status_code == 404

    # 3. Provider accepts -> customer has REQUEST_SUBMITTED + PROVIDER_ACCEPTED notifications
    assert client.post(f"/api/v1/provider/requests/{req_id}/accept", headers=ph).status_code == 200
    assert client.get("/api/v1/notifications/unread-count", headers=ch).get_json()["unread_count"] == 2

    c_notifs = client.get("/api/v1/notifications", headers=ch).get_json()["items"]
    assert c_notifs[0]["event_type"] == "PROVIDER_ACCEPTED"
    assert any(n["event_type"] == "REQUEST_SUBMITTED" for n in c_notifs)

    # 4. Mark one read & mark all read
    assert client.post(f"/api/v1/notifications/{c_notifs[0]['id']}/read", headers=ch).status_code == 200
    assert client.get("/api/v1/notifications/unread-count", headers=ch).get_json()["unread_count"] == 1

    # Provider updates status -> another notification for customer -> mark-all-read
    assert client.post(f"/api/v1/provider/requests/{req_id}/status", headers=ph, json={"status": "ON_THE_WAY"}).status_code == 200
    assert client.get("/api/v1/notifications/unread-count", headers=ch).get_json()["unread_count"] == 2
    assert client.post("/api/v1/notifications/read-all", headers=ch).status_code == 200
    assert client.get("/api/v1/notifications/unread-count", headers=ch).get_json()["unread_count"] == 0

    # 5. Web /notifications page renders cleanly
    client.post("/login", data={"email": "u6c@example.com", "password": "Password123!"})
    web_resp = client.get("/notifications")
    assert web_resp.status_code == 200
    assert "Provider Accepted Request" in web_resp.get_data(as_text=True)
