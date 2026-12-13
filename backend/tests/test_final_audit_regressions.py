"""Deep regression tests for notifications, matching, quotations, reviews, and privacy."""

from __future__ import annotations

from app.extensions import db
from app.models.complaint import Complaint
from app.models.notification import Notification
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import BreakdownRequest, Quotation, Vehicle
from app.models.user import User
from app.services.attempts import accept_attempt, reject_attempt, select_provider_for_request
from app.services.auth_service import register_user
from app.services.matching import find_matching_providers
from app.services.passwords import hash_password
from app.services.quotations import decide_quotation, submit_quotation
from app.services.requests_service import create_breakdown_request
from app.services.reviews import submit_review
from app.services.status_machine import transition_request_status


def _setup_entities():
    cust = register_user(
        name="Audit Customer",
        email="audit-cust@example.com",
        phone="9111111101",
        password="Password123!",
        role="CUSTOMER",
    )
    other_cust = register_user(
        name="Other Customer",
        email="audit-other@example.com",
        phone="9111111102",
        password="Password123!",
        role="CUSTOMER",
    )
    prov_user = register_user(
        name="Audit Provider",
        email="audit-prov@example.com",
        phone="9111111103",
        password="Password123!",
        role="PROVIDER",
    )
    admin = User(
        name="Audit Admin",
        email="audit-admin@example.com",
        phone="9111111104",
        password_hash=hash_password("Password123!"),
        role="ADMIN",
    )
    db.session.add(admin)
    db.session.flush()

    prov = ProviderProfile(
        user_id=prov_user.id,
        business_name="Audit Garage",
        address="Bengaluru",
        verification_status="APPROVED",
        availability_status="AVAILABLE",
        max_active_jobs=1,
    )
    cat = ServiceCategory(name="Mechanic", description="Mechanical repair", requires_quotation=True, is_active=True)
    other_cat = ServiceCategory(name="Towing", description="Towing", requires_quotation=True, is_active=True)
    veh = Vehicle(
        customer_id=cust.id,
        vehicle_type="FOUR_WHEELER",
        make="Tata",
        model="Nexon",
        registration_number="KA01AU0001",
    )
    db.session.add_all([prov, cat, other_cat, veh])
    db.session.flush()
    db.session.add(
        ProviderService(
            provider_id=prov.id,
            category_id=cat.id,
            indicative_min_price=30000,
            indicative_max_price=80000,
            is_active=True,
        )
    )
    db.session.add(
        ProviderArea(provider_id=prov.id, pin_code="560038", locality="Indiranagar", is_active=True)
    )
    db.session.commit()
    return cust, other_cust, prov_user, prov, admin, cat, other_cat, veh


def test_matching_edge_cases_and_real_empty_behavior(app):
    with app.app_context():
        cust, _, _, prov, _, cat, other_cat, veh = _setup_entities()
        _, req_dict = create_breakdown_request(
            customer=cust,
            vehicle_id=veh.id,
            category_id=cat.id,
            pin_code="560038",
            locality="Indiranagar",
            landmark="Metro",
            description="Engine knock",
        )
        req = db.session.get(BreakdownRequest, req_dict["id"])
        assert len(find_matching_providers(req)) == 1

        # REQUEST_SUBMITTED notification was created
        sub_notif = (
            db.session.query(Notification)
            .filter_by(user_id=cust.id, event_type="REQUEST_SUBMITTED", entity_id=req.id)
            .first()
        )
        assert sub_notif is not None

        # Offline, unverified, suspended, at-capacity, wrong category, wrong PIN all exclude provider
        prov.availability_status = "OFFLINE"
        db.session.flush()
        assert find_matching_providers(req) == []

        prov.availability_status = "AVAILABLE"
        prov.verification_status = "SUSPENDED"
        db.session.flush()
        assert find_matching_providers(req) == []

        prov.verification_status = "APPROVED"
        prov.active_job_count = 1
        db.session.flush()
        assert find_matching_providers(req) == []

        prov.active_job_count = 0
        req.pin_code = "560001"
        db.session.flush()
        assert find_matching_providers(req) == []

        req.pin_code = "560038"
        req.category_id = other_cat.id
        db.session.flush()
        assert find_matching_providers(req) == []


def test_quotations_reviews_privacy_and_complaint_notifications(app, client):
    with app.app_context():
        cust, other_cust, prov_user, prov, _, cat, _, veh = _setup_entities()
        _, req_dict = create_breakdown_request(
            customer=cust,
            vehicle_id=veh.id,
            category_id=cat.id,
            pin_code="560038",
            locality="Indiranagar",
            landmark="100ft Rd",
            description="Clutch issue",
        )
        req_id = req_dict["id"]
        select_provider_for_request(customer=cust, request_id=req_id, provider_id=prov.id)
        cust_id, other_id, prov_uid = cust.id, other_cust.id, prov_user.id

    # Pre-acceptance privacy via API
    prov_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "audit-prov@example.com", "password": "Password123!"},
    ).get_json()["access_token"]
    cust_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "audit-cust@example.com", "password": "Password123!"},
    ).get_json()["access_token"]

    pre_prov_detail = client.get(
        f"/api/v1/requests/{req_id}",
        headers={"Authorization": f"Bearer {prov_tok}"},
    ).get_json()
    assert "customer_contact" not in pre_prov_detail

    pre_cust_detail = client.get(
        f"/api/v1/requests/{req_id}",
        headers={"Authorization": f"Bearer {cust_tok}"},
    ).get_json()
    assert "assigned_provider" not in pre_cust_detail

    # Accept request
    with app.app_context():
        accept_attempt(provider_user=db.session.get(User, prov_uid), request_id=req_id)

    # Post-acceptance contact exposure
    post_prov_detail = client.get(
        f"/api/v1/requests/{req_id}",
        headers={"Authorization": f"Bearer {prov_tok}"},
    ).get_json()
    assert post_prov_detail["customer_contact"]["phone"] == "9111111101"

    # Itemized decimal quotation via provider web
    client.post("/login", data={"email": "audit-prov@example.com", "password": "Password123!"})
    q_resp = client.post(
        "/provider/requests",
        data={
            "action": "submit_quotation",
            "request_id": str(req_id),
            "service_description": "Clutch plate adjustment",
            "labour_rupees": "150.50",
            "parts_rupees": "99.50",
            "additional_rupees": "0",
            "amount_rupees": "250",
            "notes": "Includes road test",
        },
        follow_redirects=True,
    )
    assert q_resp.status_code == 200

    with app.app_context():
        q1 = db.session.query(Quotation).filter_by(request_id=req_id, version=1).first()
        assert q1 is not None
        assert q1.amount == 25000
        assert "₹150.50" in (q1.notes or "")
        assert "₹99.50" in (q1.notes or "")

        # Revision supersedes v1
        submit_quotation(
            provider_user=db.session.get(User, prov_uid),
            request_id=req_id,
            amount=0,
            notes="Zero-cost goodwill check",
        )
        db.session.refresh(q1)
        assert q1.status == "SUPERSEDED"

        # Review before COMPLETED fails (409)
        try:
            submit_review(customer=db.session.get(User, cust_id), request_id=req_id, rating=5)
            raise AssertionError("Expected 409 before completion")
        except Exception as err:
            assert getattr(err, "status_code", None) == 409

        # Accept v2 quotation and complete job (ACCEPTED -> ON_THE_WAY -> WORK_STARTED -> COMPLETED)
        decide_quotation(customer=db.session.get(User, cust_id), request_id=req_id, decision="ACCEPT")
        transition_request_status(
            actor=db.session.get(User, prov_uid),
            request_id=req_id,
            target_status="ON_THE_WAY",
        )
        transition_request_status(
            actor=db.session.get(User, prov_uid),
            request_id=req_id,
            target_status="WORK_STARTED",
        )
        transition_request_status(
            actor=db.session.get(User, prov_uid),
            request_id=req_id,
            target_status="COMPLETED",
        )

        # Invalid rating, wrong owner, valid review, duplicate review
        for bad_rating in (0, 6):
            try:
                submit_review(customer=db.session.get(User, cust_id), request_id=req_id, rating=bad_rating)
                raise AssertionError("Expected 422 for invalid rating")
            except Exception as err:
                assert getattr(err, "status_code", None) == 422

        try:
            submit_review(customer=db.session.get(User, other_id), request_id=req_id, rating=4)
            raise AssertionError("Expected 404 for wrong customer")
        except Exception as err:
            assert getattr(err, "status_code", None) == 404

        submit_review(customer=db.session.get(User, cust_id), request_id=req_id, rating=4, comment="Good")
        try:
            submit_review(customer=db.session.get(User, cust_id), request_id=req_id, rating=5)
            raise AssertionError("Expected 409 for duplicate review")
        except Exception as err:
            assert getattr(err, "status_code", None) == 409

        prov_refreshed = db.session.query(ProviderProfile).filter_by(user_id=prov_uid).first()
        assert prov_refreshed.rating_avg == 4.0
        assert prov_refreshed.rating_count == 1

    # Complaint update triggers COMPLAINT_UPDATED notification
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "audit-admin@example.com", "password": "Password123!"},
    ).get_json()["access_token"]
    with app.app_context():
        comp = Complaint(
            request_id=req_id,
            reporter_user_id=cust_id,
            subject="Delay check",
            description="Checking status update notification",
            status="OPEN",
        )
        db.session.add(comp)
        db.session.commit()
        comp_id = comp.id

    patch_resp = client.patch(
        f"/api/v1/admin/complaints/{comp_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"status": "RESOLVED", "admin_note": "Resolved in audit"},
    )
    assert patch_resp.status_code == 200
    with app.app_context():
        comp_notif = (
            db.session.query(Notification)
            .filter_by(user_id=cust_id, event_type="COMPLAINT_UPDATED", entity_id=comp_id)
            .first()
        )
        assert comp_notif is not None
