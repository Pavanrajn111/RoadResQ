"""Tests for controlled Demo Provider Mode (matching, security, full workflow, and UI/API)."""

from __future__ import annotations

import pytest

from app import create_app
from app.extensions import db
from app.models.notification import Notification
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import BreakdownRequest, Quotation, Vehicle
from app.models.user import User
from app.services.admin_analytics import get_request_analytics
from app.services.auth_service import register_user
from app.services.demo_providers import DEMO_DISCLAIMER, reset_demo_data
from app.services.matching import find_hybrid_providers


def _seed_real_setup():
    cust = register_user(
        name="Demo Test Customer",
        email="demo-cust@example.com",
        phone="9222222201",
        password="Password123!",
        role="CUSTOMER",
    )
    real_prov_user = register_user(
        name="Real Provider",
        email="real-prov@example.com",
        phone="9222222202",
        password="Password123!",
        role="PROVIDER",
    )
    cat_mech = ServiceCategory(name="Mechanic", description="Mechanical repair", requires_quotation=True, is_active=True)
    cat_tyre = ServiceCategory(name="Tyre Puncture", description="Tyre & puncture", requires_quotation=False, is_active=True)
    veh = Vehicle(
        customer_id=cust.id,
        vehicle_type="FOUR_WHEELER",
        make="Hyundai",
        model="Creta",
        registration_number="KA02DM1234",
    )
    db.session.add_all([cat_mech, cat_tyre, veh])
    db.session.flush()

    real_prov = ProviderProfile(
        user_id=real_prov_user.id,
        business_name="Real Verified Garage",
        address="Indiranagar, Bengaluru",
        verification_status="APPROVED",
        availability_status="AVAILABLE",
        is_demo=False,
    )
    db.session.add(real_prov)
    db.session.flush()
    db.session.add(
        ProviderService(
            provider_id=real_prov.id,
            category_id=cat_mech.id,
            indicative_min_price=40000,
            indicative_max_price=90000,
            is_active=True,
        )
    )
    db.session.add(
        ProviderArea(provider_id=real_prov.id, pin_code="560038", locality="Indiranagar", is_active=True)
    )
    db.session.commit()
    return cust, real_prov, cat_mech, cat_tyre, veh


def test_production_rejects_unapproved_demo_provider_mode():
    with pytest.raises(RuntimeError, match="DEMO_PROVIDER_MODE"):
        create_app(
            "production",
            {
                "SECRET_KEY": "a-real-random-secret-key-for-test",
                "JWT_SECRET_KEY": "a-real-random-jwt-secret-for-test",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "UPLOAD_FOLDER": "C:/tmp/roadresq_uploads",
                "PUBLIC_BASE_URL": "https://roadresq.example.com",
                "DEMO_PROVIDER_MODE": True,
                "ALLOW_DEMO_MODE_IN_PRODUCTION": False,
            },
        )


def test_hybrid_matching_priority_stability_and_disabled_mode(app, client):
    with app.app_context():
        cust, real_prov, cat_mech, cat_tyre, _ = _seed_real_setup()
        cat_mech_id = cat_mech.id

        # Disabled by default -> uncovered PIN returns empty state
        assert app.config["DEMO_PROVIDER_MODE"] is False
        items, used_demo = find_hybrid_providers(category_id=cat_mech.id, pin_code="400001", locality="Andheri")
        assert items == []
        assert used_demo is False

        # Enable DEMO_PROVIDER_MODE
        app.config["DEMO_PROVIDER_MODE"] = True

        # Priority 1: Real provider exists for 560038 + Mechanic -> returns ONLY real provider
        real_items, used_demo_real = find_hybrid_providers(
            category_id=cat_mech.id, pin_code="560038", locality="Indiranagar"
        )
        assert used_demo_real is False
        assert len(real_items) == 1
        assert real_items[0]["provider_id"] == real_prov.id
        assert real_items[0]["is_demo"] is False

        # Priority 2: Uncovered PIN returns 6 stable, distinct demo providers
        demo_a1, used_a1 = find_hybrid_providers(
            category_id=cat_mech.id, pin_code="400001", locality="Andheri West", landmark="Metro"
        )
        demo_a2, used_a2 = find_hybrid_providers(
            category_id=cat_mech.id, pin_code="400001", locality="Andheri West", landmark="Metro"
        )
        assert used_a1 is True and used_a2 is True
        assert len(demo_a1) == 6
        assert demo_a1 == demo_a2  # Stable across refreshes
        assert len({d["provider_id"] for d in demo_a1}) == 6
        assert all(d["is_demo"] is True for d in demo_a1)
        assert all("Andheri West" in d["address"] for d in demo_a1)

        # Different location & category produce location-appropriate results
        demo_b, used_b = find_hybrid_providers(
            category_id=cat_tyre.id, pin_code="110001", locality="Connaught Place"
        )
        assert used_b is True
        assert len(demo_b) == 6
        assert all("Connaught Place" in d["address"] for d in demo_b)
        assert all(d["category_name"] == "Tyre Puncture" for d in demo_b)

    # Verify API match-preview response metadata
    cust_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "demo-cust@example.com", "password": "Password123!"},
    ).get_json()["access_token"]
    preview_resp = client.get(
        f"/api/v1/providers/match-preview?category_id={cat_mech_id}&pin_code=400001&locality=Andheri+West",
        headers={"Authorization": f"Bearer {cust_tok}"},
    )
    assert preview_resp.status_code == 200
    pdata = preview_resp.get_json()
    assert pdata["is_demo_mode"] is True
    assert pdata["disclaimer"] == DEMO_DISCLAIMER
    assert len(pdata["items"]) == 6


def test_full_demo_provider_end_to_end_workflow_and_isolation(app, client):
    app.config["DEMO_PROVIDER_MODE"] = True
    with app.app_context():
        cust, _, cat_mech, cat_tyre, veh = _seed_real_setup()
        cust_id, veh_id, cat_mech_id, cat_tyre_id = cust.id, veh.id, cat_mech.id, cat_tyre.id

    # Log in as customer on web
    client.post("/login", data={"email": "demo-cust@example.com", "password": "Password123!"})

    # 1. Create request in uncovered location (400001, Andheri West) without pre-selection
    sub = client.post(
        "/customer/request/new",
        data={
            "vehicle_id": str(veh_id),
            "category_id": str(cat_mech_id),
            "pin_code": "400001",
            "locality": "Andheri West",
            "landmark": "DN Nagar Metro",
            "description": "Engine stall near junction",
        },
        follow_redirects=True,
    )
    assert sub.status_code == 200
    html = sub.get_data(as_text=True)
    assert DEMO_DISCLAIMER in html
    assert "Demo Provider" in html
    assert "Select This Shop" in html

    with app.app_context():
        req = db.session.query(BreakdownRequest).filter_by(pin_code="400001").first()
        assert req is not None
        req_id = req.id
        demo_provs, _ = find_hybrid_providers(category_id=cat_mech_id, pin_code="400001", locality="Andheri West")
        chosen_prov_id = demo_provs[0]["provider_id"]
        chosen_prov = db.session.get(ProviderProfile, chosen_prov_id)
        chosen_email = db.session.get(User, chosen_prov.user_id).email

    # 2. Customer selects the demo shop
    sel = client.post(
        f"/customer/requests/{req_id}",
        data={"action": "select_provider", "provider_id": str(chosen_prov_id)},
        follow_redirects=True,
    )
    assert sel.status_code == 200
    assert "Waiting for Provider Response" in sel.get_data(as_text=True)

    with app.app_context():
        db.session.expire_all()
        req = db.session.get(BreakdownRequest, req_id)
        assert req.is_demo is True
        # Demo requests are excluded from genuine operational analytics
        analytics = get_request_analytics()
        assert analytics["by_area"] == []

    # 3. Demo provider logs in, accepts, and submits itemized quotation
    client.post("/logout")
    client.post("/login", data={"email": chosen_email, "password": "DemoProvider!123"})

    prov_reqs = client.get("/provider/requests").get_data(as_text=True)
    assert req.reference_number in prov_reqs

    acc = client.post(
        "/provider/requests",
        data={"action": "accept", "request_id": str(req_id)},
        follow_redirects=True,
    )
    assert acc.status_code == 200

    qt = client.post(
        "/provider/requests",
        data={
            "action": "submit_quotation",
            "request_id": str(req_id),
            "service_description": "Fuel pump inspection & relay fix",
            "labour_rupees": "250",
            "parts_rupees": "150",
            "additional_rupees": "50",
            "amount_rupees": "450",
            "notes": "Demo itemized quote",
        },
        follow_redirects=True,
    )
    assert qt.status_code == 200

    with app.app_context():
        q = db.session.query(Quotation).filter_by(request_id=req_id).first()
        assert q is not None
        assert q.amount == 45000

    # 4. Customer accepts quotation
    client.post("/logout")
    client.post("/login", data={"email": "demo-cust@example.com", "password": "Password123!"})
    dec = client.post(
        f"/customer/requests/{req_id}",
        data={"action": "quotation_decision", "decision": "ACCEPT"},
        follow_redirects=True,
    )
    assert dec.status_code == 200

    # 5. Demo provider completes lifecycle (ON_THE_WAY -> WORK_STARTED -> COMPLETED)
    client.post("/logout")
    client.post("/login", data={"email": chosen_email, "password": "DemoProvider!123"})
    for st in ("ON_THE_WAY", "WORK_STARTED", "COMPLETED"):
        tr = client.post(
            "/provider/requests",
            data={"action": "update_status", "request_id": str(req_id), "status": st},
            follow_redirects=True,
        )
        assert tr.status_code == 200

    # 6. Customer submits review & verifies notifications
    client.post("/logout")
    client.post("/login", data={"email": "demo-cust@example.com", "password": "Password123!"})
    rev = client.post(
        f"/customer/requests/{req_id}",
        data={"action": "submit_review", "rating": "5", "comment": "Great demo flow!"},
        follow_redirects=True,
    )
    assert rev.status_code == 200
    assert "Your Rating:" in rev.get_data(as_text=True)

    with app.app_context():
        notifs = db.session.query(Notification).filter_by(user_id=cust_id, entity_id=req_id).all()
        assert len(notifs) >= 3

        # 7. Second location + second category with pre-selection works too
        demo_2, _ = find_hybrid_providers(category_id=cat_tyre_id, pin_code="600001", locality="George Town")
        second_prov_id = demo_2[0]["provider_id"]

    sub2 = client.post(
        "/customer/request/new",
        data={
            "vehicle_id": str(veh_id),
            "category_id": str(cat_tyre_id),
            "pin_code": "600001",
            "locality": "George Town",
            "landmark": "Parrys Corner",
            "description": "Front tyre puncture",
            "preferred_provider_id": str(second_prov_id),
        },
        follow_redirects=True,
    )
    assert sub2.status_code == 200
    assert "Waiting for Provider Response" in sub2.get_data(as_text=True)

    # 8. Reset demo data removes demo requests & demo providers while keeping real provider intact
    with app.app_context():
        res = reset_demo_data()
        assert res["deleted_demo_requests"] == 2
        assert res["deleted_demo_providers"] == 6
        assert db.session.query(ProviderProfile).filter_by(is_demo=False).count() == 1
        assert db.session.query(ProviderProfile).filter_by(is_demo=True).count() == 0
