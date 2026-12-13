"""Stage 5 tests: StatusMachine, quotations, history, service summary, reviews, admin monitor."""

from __future__ import annotations

from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import ProviderAttempt, Quotation, Vehicle
from app.models.user import User
from app.services.auth_service import hash_password, issue_token_pair, register_user


def _auth_header(user):
    return {"Authorization": f"Bearer {issue_token_pair(user)['access_token']}"}


def _bootstrap_accepted_request(client, *, requires_quotation: bool = True):
    cust = register_user(name="Cust5", email="c5@example.com", phone="9000000051", password="Password123!")
    prov_u = register_user(
        name="Prov5", email="p5@example.com", phone="9000000052", password="Password123!", role="PROVIDER"
    )
    admin = User(
        name="Admin5",
        email="a5@example.com",
        phone="9000000053",
        password_hash=hash_password("Password123!"),
        role="ADMIN",
        account_status="ACTIVE",
    )
    db.session.add(admin)
    cat = ServiceCategory(name="Towing5", description="Tow", requires_quotation=requires_quotation)
    db.session.add(cat)
    db.session.flush()

    prov = ProviderProfile(
        user_id=prov_u.id,
        business_name="Tow5",
        address="Bengaluru",
        verification_status="APPROVED",
        availability_status="AVAILABLE",
    )
    db.session.add(prov)
    db.session.flush()
    db.session.add(
        ProviderService(
            provider_id=prov.id,
            category_id=cat.id,
            indicative_min_price=50000,
            indicative_max_price=100000,
            is_active=True,
        )
    )
    db.session.add(ProviderArea(provider_id=prov.id, pin_code="560038", locality="Indiranagar", is_active=True))
    v = Vehicle(
        customer_id=cust.id, vehicle_type="FOUR_WHEELER", make="Honda", model="City", registration_number="KA01ZZ5555"
    )
    db.session.add(v)
    db.session.commit()

    ch, ph, ah = _auth_header(cust), _auth_header(prov_u), _auth_header(admin)
    req_id = client.post(
        "/api/v1/requests",
        headers=ch,
        json={
            "vehicle_id": v.id,
            "category_id": cat.id,
            "pin_code": "560038",
            "locality": "Indiranagar",
            "landmark": "100ft Road",
            "description": "Engine stalled",
        },
    ).get_json()["id"]

    client.post(f"/api/v1/requests/{req_id}/select-provider", headers=ch, json={"provider_id": prov.id})
    client.post(f"/api/v1/provider/requests/{req_id}/accept", headers=ph)
    return req_id, prov.id, ch, ph, ah


def test_full_quotation_status_machine_summary_and_review_flow(app, client):
    with app.app_context():
        req_id, prov_id, ch, ph, ah = _bootstrap_accepted_request(client, requires_quotation=True)

    # Illegal jump: ACCEPTED -> COMPLETED (409)
    assert (
        client.post(f"/api/v1/provider/requests/{req_id}/status", headers=ph, json={"status": "COMPLETED"}).status_code
        == 409
    )

    # Customer cannot mark provider status, and a cancellation needs a reason.
    assert (
        client.post(f"/api/v1/provider/requests/{req_id}/status", headers=ch, json={"status": "ON_THE_WAY"}).status_code
        == 403
    )
    missing_reason = client.post(f"/api/v1/requests/{req_id}/cancel", headers=ch)
    assert missing_reason.status_code == 422

    # ACCEPTED -> ON_THE_WAY
    assert (
        client.post(f"/api/v1/provider/requests/{req_id}/status", headers=ph, json={"status": "ON_THE_WAY"}).status_code
        == 200
    )

    # ON_THE_WAY -> WORK_STARTED blocked until quotation is accepted (409)
    blocked = client.post(
        f"/api/v1/provider/requests/{req_id}/status", headers=ph, json={"status": "WORK_STARTED"}
    )
    assert blocked.status_code == 409
    assert blocked.get_json()["error"]["code"] == "QUOTATION_REQUIRED"

    # Provider submits quotation v1 (80000 paise) then revises to v2 (90000 paise)
    q1 = client.post(
        f"/api/v1/provider/requests/{req_id}/quotation",
        headers=ph,
        json={"amount": 80000, "notes": "Initial estimate"},
    )
    assert q1.status_code == 201 and q1.get_json()["version"] == 1

    q2 = client.post(
        f"/api/v1/provider/requests/{req_id}/quotation",
        headers=ph,
        json={"amount": 90000, "notes": "Updated with flatbed"},
    )
    assert q2.status_code == 201 and q2.get_json()["version"] == 2

    with app.app_context():
        v1 = db.session.get(Quotation, q1.get_json()["id"])
        assert v1 is not None and v1.status == "SUPERSEDED"

    # Customer accepts v2
    dec = client.post(
        f"/api/v1/requests/{req_id}/quotation/decision",
        headers=ch,
        json={"decision": "ACCEPT"},
    )
    assert dec.status_code == 200 and dec.get_json()["status"] == "ACCEPTED"

    # Now WORK_STARTED succeeds
    assert (
        client.post(f"/api/v1/provider/requests/{req_id}/status", headers=ph, json={"status": "WORK_STARTED"}).status_code
        == 200
    )

    # WORK_STARTED cannot be cancelled even by provider or admin (409)
    assert client.post(f"/api/v1/requests/{req_id}/cancel", headers=ph).status_code == 409
    assert client.post(f"/api/v1/requests/{req_id}/cancel", headers=ah).status_code == 409

    # Customer cannot review before COMPLETED (409)
    assert (
        client.post(f"/api/v1/requests/{req_id}/review", headers=ch, json={"rating": 5}).status_code == 409
    )

    # WORK_STARTED -> COMPLETED releases provider capacity
    comp = client.post(
        f"/api/v1/provider/requests/{req_id}/status", headers=ph, json={"status": "COMPLETED"}
    )
    assert comp.status_code == 200 and comp.get_json()["status"] == "COMPLETED"

    with app.app_context():
        prov = db.session.get(ProviderProfile, prov_id)
        assert prov is not None
        assert prov.active_job_count == 0
        assert prov.availability_status == "AVAILABLE"

    # Customer submits review (rating=5); duplicate review rejected (409)
    rev = client.post(
        f"/api/v1/requests/{req_id}/review",
        headers={**ch, "Idempotency-Key": "rev-1"},
        json={"rating": 5, "comment": "Prompt and professional"},
    )
    assert rev.status_code == 201
    assert client.post(f"/api/v1/requests/{req_id}/review", headers=ch, json={"rating": 4}).status_code == 409

    # Summary & History & Admin Dashboard
    summary = client.get(f"/api/v1/requests/{req_id}/summary", headers=ch).get_json()
    assert summary["accepted_quotation"]["amount"] == 90000
    assert summary["review"]["rating"] == 5
    assert [h["new_status"] for h in summary["history"]] == [
        "ACCEPTED",
        "ON_THE_WAY",
        "WORK_STARTED",
        "COMPLETED",
    ]

    dash = client.get("/api/v1/admin/dashboard", headers=ah)
    assert dash.status_code == 200
    assert dash.get_json()["completed_requests"] == 1
    assert client.get("/api/v1/admin/requests", headers=ah).status_code == 200


def test_provider_cancel_after_accept_releases_capacity(app, client):
    with app.app_context():
        req_id, prov_id, ch, ph, _ = _bootstrap_accepted_request(client, requires_quotation=False)

    on_the_way = client.post(
        f"/api/v1/provider/requests/{req_id}/status",
        headers=ph,
        json={"status": "ON_THE_WAY"},
    )
    assert on_the_way.status_code == 200
    cancel = client.post(f"/api/v1/requests/{req_id}/cancel", headers=ph, json={"note": "Truck breakdown"})
    assert cancel.status_code == 200
    assert cancel.get_json()["status"] == "PENDING"

    with app.app_context():
        prov = db.session.get(ProviderProfile, prov_id)
        assert prov is not None
        assert prov.active_job_count == 0
        assert prov.availability_status == "AVAILABLE"
        attempt = db.session.query(ProviderAttempt).filter_by(
            request_id=req_id, provider_id=prov_id
        ).one()
        assert attempt.outcome == "CANCELLED"


def test_customer_cancellation_after_acceptance_releases_capacity(app, client):
    with app.app_context():
        req_id, prov_id, ch, _, _ = _bootstrap_accepted_request(client, requires_quotation=False)

    cancel = client.post(
        f"/api/v1/requests/{req_id}/cancel",
        headers=ch,
        json={"note": "Plans changed"},
    )
    assert cancel.status_code == 200
    assert cancel.get_json()["status"] == "CANCELLED"

    with app.app_context():
        prov = db.session.get(ProviderProfile, prov_id)
        assert prov is not None
        assert prov.active_job_count == 0
