"""Stage U4 tests: provider dashboard, tabs, job detail, reviews, profile, and pre-acceptance privacy."""

from __future__ import annotations

from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import BreakdownRequest, Vehicle
from app.services.auth_service import issue_token_pair, register_user


def test_provider_pre_acceptance_privacy_and_u4_screens(app, client):
    with app.app_context():
        cust = register_user(name="SecretCustomerName", email="u4c@example.com", phone="9988776655", password="Password123!")
        prov_u = register_user(name="U4Prov", email="u4p@example.com", phone="9000000044", password="Password123!", role="PROVIDER")
        cat = ServiceCategory(name="MechanicU4", description="Repair", requires_quotation=False)
        db.session.add(cat)
        db.session.flush()
        prov = ProviderProfile(
            user_id=prov_u.id,
            business_name="U4 Garage",
            address="Indiranagar",
            verification_status="APPROVED",
            availability_status="AVAILABLE",
        )
        db.session.add(prov)
        db.session.flush()
        db.session.add(ProviderService(provider_id=prov.id, category_id=cat.id, indicative_min_price=30000, indicative_max_price=60000, is_active=True))
        db.session.add(ProviderArea(provider_id=prov.id, pin_code="560038", locality="Indiranagar", is_active=True))
        v = Vehicle(customer_id=cust.id, vehicle_type="TWO_WHEELER", make="TVS", model="Apache", registration_number="KA01U401")
        db.session.add(v)
        db.session.commit()

        ch = {"Authorization": f"Bearer {issue_token_pair(cust)['access_token']}"}
        ph = {"Authorization": f"Bearer {issue_token_pair(prov_u)['access_token']}"}
        req_id = client.post(
            "/api/v1/requests",
            headers=ch,
            json={"vehicle_id": v.id, "category_id": cat.id, "pin_code": "560038", "locality": "Indiranagar", "landmark": "CMH Road", "description": "Chain snapped"},
        ).get_json()["id"]
        client.post(f"/api/v1/requests/{req_id}/select-provider", headers=ch, json={"provider_id": prov.id})

    # 1. API privacy check BEFORE acceptance: no customer_contact exposed
    api_list = client.get("/api/v1/provider/requests", headers=ph).get_json()
    assert len(api_list["items"]) == 1
    assert "customer_contact" not in api_list["items"][0]["request"]

    # 2. Web login as provider -> check /provider/requests & /provider/requests/<id> BEFORE acceptance
    client.post("/login", data={"email": "u4p@example.com", "password": "Password123!"})
    inbox_html = client.get("/provider/requests?tab=inbox").get_data(as_text=True)
    assert "Chain snapped" in inbox_html
    assert "SecretCustomerName" not in inbox_html
    assert "9988776655" not in inbox_html

    pre_detail = client.get(f"/provider/requests/{req_id}").get_data(as_text=True)
    assert "Hidden until you accept this request" in pre_detail
    assert "SecretCustomerName" not in pre_detail
    assert "9988776655" not in pre_detail

    # 3. Provider accepts -> customer contact IS revealed + dashboard shows prominent next action
    client.post("/provider/requests", data={"action": "accept", "request_id": str(req_id)})

    post_detail = client.get(f"/provider/requests/{req_id}").get_data(as_text=True)
    assert "SecretCustomerName" in post_detail
    assert "9988776655" in post_detail

    dash_html = client.get("/provider/dashboard").get_data(as_text=True)
    assert "Current Active Job — Next Action" in dash_html
    assert "Mark On The Way" in dash_html

    # 4. Reviews & Profile pages load cleanly
    assert client.get("/provider/reviews").status_code == 200
    assert client.get("/provider/profile").status_code == 200
