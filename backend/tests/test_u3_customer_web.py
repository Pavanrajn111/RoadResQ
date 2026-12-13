"""Stage U3 tests: customer dashboard, 4-step wizard, vehicle edit, profile, filters, comparison."""

from __future__ import annotations

from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import BreakdownRequest, Vehicle
from app.services.auth_service import register_user


def test_customer_dashboard_vehicles_edit_and_profile(app, client):
    with app.app_context():
        cust = register_user(name="U3Cust", email="u3c@example.com", phone="9000000031", password="Password123!")
        cust_id = cust.id

    client.post("/login", data={"email": "u3c@example.com", "password": "Password123!"})

    # Add & edit vehicle
    client.post(
        "/customer/vehicles",
        data={"action": "add", "vehicle_type": "TWO_WHEELER", "make": "Honda", "model": "Activa", "registration_number": "KA01U301"},
    )
    with app.app_context():
        v = db.session.query(Vehicle).filter(Vehicle.customer_id == cust_id).first()
        assert v is not None
        v_id = v.id

    client.post(
        "/customer/vehicles",
        data={"action": "edit", "vehicle_id": str(v_id), "vehicle_type": "TWO_WHEELER", "make": "Honda", "model": "Activa 6G", "registration_number": "KA01U301"},
    )
    with app.app_context():
        assert db.session.get(Vehicle, v_id).model == "Activa 6G"

    # Profile update
    prof_resp = client.post(
        "/customer/profile",
        data={"name": "U3 Cust Updated", "phone": "9000000039", "preferred_area": "Indiranagar"},
        follow_redirects=True,
    )
    assert prof_resp.status_code == 200
    assert "U3 Cust Updated" in prof_resp.get_data(as_text=True)

    # Dashboard shows Default vehicle badge
    dash = client.get("/customer/dashboard").get_data(as_text=True)
    assert "Activa 6G" in dash
    assert "Default" in dash
    assert 'aria-label="Mobile primary navigation"' in dash
    assert "Get help" in dash


def test_wizard_comparison_history_filter_and_privacy(app, client):
    with app.app_context():
        cust = register_user(name="U3Wiz", email="u3w@example.com", phone="9000000032", password="Password123!")
        pu1 = register_user(name="P1", email="u3p1@example.com", phone="9000000033", password="Password123!", role="PROVIDER")
        pu2 = register_user(name="P2", email="u3p2@example.com", phone="9000000034", password="Password123!", role="PROVIDER")
        cat = ServiceCategory(name="PunctureU3", description="Tyre fix", requires_quotation=False)
        db.session.add(cat)
        db.session.flush()
        for pu, bname, price in [(pu1, "Garage One", 25000), (pu2, "Garage Two", 35000)]:
            p = ProviderProfile(
                user_id=pu.id,
                business_name=bname,
                address="Indiranagar",
                verification_status="APPROVED",
                availability_status="AVAILABLE",
            )
            db.session.add(p)
            db.session.flush()
            db.session.add(ProviderService(provider_id=p.id, category_id=cat.id, indicative_min_price=price, indicative_max_price=price + 10000, is_active=True))
            db.session.add(ProviderArea(provider_id=p.id, pin_code="560038", locality="Indiranagar", is_active=True))
        v = Vehicle(customer_id=cust.id, vehicle_type="FOUR_WHEELER", make="Maruti", model="Swift", registration_number="KA01W333")
        db.session.add(v)
        db.session.commit()
        v_id, cat_id, p1_id = v.id, cat.id, db.session.query(ProviderProfile).filter_by(business_name="Garage One").first().id

    client.post("/login", data={"email": "u3w@example.com", "password": "Password123!"})

    # Wizard renders 5 steps, suggestion chips & nearby provider preview filters
    wiz = client.get("/customer/request/new").get_data(as_text=True)
    assert "Step 1: Select Your Vehicle" in wiz
    assert "Step 2: Select Breakdown Category" in wiz
    assert "Step 3: Enter Location" in wiz
    assert "Step 4: Problem Description" in wiz
    assert "Step 5: Review" in wiz
    assert "rr-problem-chip" in wiz
    assert 'id="useLocationBtn"' in wiz
    assert "Shares your current location with OpenStreetMap" in wiz
    assert 'id="wizardForm" novalidate' in wiz
    assert 'id="nearbyProvidersSection"' in wiz
    assert 'id="wizMinRating"' in wiz
    assert 'id="wizMaxPrice"' in wiz

    # Match preview endpoint returns eligible providers for category + PIN
    preview = client.get(f"/api/v1/providers/match-preview?category_id={cat_id}&pin_code=560038")
    assert preview.status_code == 200
    preview_data = preview.get_json()
    assert len(preview_data["items"]) == 2
    assert preview_data["items"][0]["locality"] == "Indiranagar"

    # Uncovered PIN returns real empty list with clear guidance (no fake shops)
    custom_preview = client.get(
        f"/api/v1/providers/match-preview?category_id={cat_id}&pin_code=400001"
    )
    assert custom_preview.status_code == 200
    custom_data = custom_preview.get_json()
    assert custom_data["items"] == []
    assert "No verified providers" in custom_data["message"]

    # Submit request via wizard
    submitted = client.post(
        "/customer/request/new",
        data={
            "vehicle_id": str(v_id),
            "category_id": str(cat_id),
            "pin_code": "560038",
            "locality": "Indiranagar",
            "landmark": "Metro",
            "description": "Flat rear tyre",
        },
    )
    assert submitted.status_code == 302
    assert "/customer/requests/" in submitted.headers["Location"]
    with app.app_context():
        req_id = db.session.query(BreakdownRequest).first().id

    # Request detail shows submitted fields, initial timeline, filters & hides provider phone before acceptance
    detail = client.get(f"/customer/requests/{req_id}").get_data(as_text=True)
    assert "Request Submitted:" in detail
    assert "Submitted:" in detail
    assert "Four-Wheeler" in detail
    assert "Breakdown request submitted" in detail
    assert 'id="detMinRating"' in detail
    assert 'id="detMaxPrice"' in detail
    assert "Compare Selected" in detail
    assert "9000000033" not in detail

    # Select provider -> shows response-window countdown (not arrival ETA)
    client.post(
        f"/customer/requests/{req_id}",
        data={"action": "select_provider", "provider_id": str(p1_id)},
    )
    waiting = client.get(f"/customer/requests/{req_id}").get_data(as_text=True)
    assert "Provider response deadline" in waiting

    # History filters
    assert req_id is not None
    active_list = client.get("/customer/requests?filter=active").get_data(as_text=True)
    assert "Flat rear tyre" in active_list
    comp_list = client.get("/customer/requests?filter=completed").get_data(as_text=True)
    assert "No Matching Requests" in comp_list

    # Pre-selecting preferred_provider_id in wizard auto-sends the offer on submit
    pre_sub = client.post(
        "/customer/request/new",
        data={
            "vehicle_id": str(v_id),
            "category_id": str(cat_id),
            "pin_code": "560038",
            "locality": "Indiranagar",
            "landmark": "100ft Road",
            "description": "Battery dead on roadside",
            "preferred_provider_id": str(p1_id),
        },
        follow_redirects=True,
    )
    assert pre_sub.status_code == 200
    assert "Provider response deadline" in pre_sub.get_data(as_text=True)
