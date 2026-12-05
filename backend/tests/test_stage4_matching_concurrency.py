"""Stage 4 unit & integration tests: matching, attempts, timeout, re-selection, concurrency."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from app import create_app
from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import BreakdownRequest, ProviderAttempt, RequestStatusHistory, Vehicle
from app.services.attempts import accept_attempt, expire_overdue_attempts
from app.services.auth_service import issue_token_pair, register_user


def _auth_header(user):
    return {"Authorization": f"Bearer {issue_token_pair(user)['access_token']}"}


def _setup_provider(
    *,
    email: str,
    business_name: str,
    category_id: int,
    pin_code: str = "560038",
    min_price: int = 30000,
    verification_status: str = "APPROVED",
    availability_status: str = "AVAILABLE",
    active_job_count: int = 0,
    max_active_jobs: int = 1,
    rating_avg: float | None = None,
    rating_count: int = 0,
):
    u = register_user(
        name=business_name, email=email, phone="9000000099", password="Password123!", role="PROVIDER"
    )
    p = ProviderProfile(
        user_id=u.id,
        business_name=business_name,
        address="Bengaluru",
        verification_status=verification_status,
        availability_status=availability_status,
        active_job_count=active_job_count,
        max_active_jobs=max_active_jobs,
        rating_avg=rating_avg,
        rating_count=rating_count,
    )
    db.session.add(p)
    db.session.flush()
    db.session.add(
        ProviderService(
            provider_id=p.id,
            category_id=category_id,
            indicative_min_price=min_price,
            indicative_max_price=min_price + 20000,
            is_active=True,
        )
    )
    db.session.add(ProviderArea(provider_id=p.id, pin_code=pin_code, locality="Area", is_active=True))
    db.session.commit()
    return u, p


def test_matching_filters_ineligible_and_sorts_by_price(app, client):
    with app.app_context():
        cust = register_user(name="Cust", email="mc@example.com", phone="9000000001", password="Password123!")
        cat = ServiceCategory(name="Puncture", description="Tyre", requires_quotation=False)
        db.session.add(cat)
        db.session.flush()

        v = Vehicle(
            customer_id=cust.id, vehicle_type="TWO_WHEELER", make="Honda", model="Activa", registration_number="KA01AA1111"
        )
        db.session.add(v)
        db.session.flush()

        # Eligible cheaper provider (rating_count < 3 -> rating_avg hidden)
        _, p1 = _setup_provider(
            email="p1@example.com", business_name="Cheaper Aid", category_id=cat.id, min_price=20000, rating_avg=4.5, rating_count=2
        )
        # Eligible pricier provider (rating_count >= 3 -> rating_avg shown)
        _, p2 = _setup_provider(
            email="p2@example.com", business_name="Pricier Aid", category_id=cat.id, min_price=40000, rating_avg=4.8, rating_count=5
        )
        # Ineligible: unverified, wrong PIN, busy
        _setup_provider(
            email="p3@example.com", business_name="Unverified", category_id=cat.id, verification_status="PENDING_VERIFICATION"
        )
        _setup_provider(
            email="p4@example.com", business_name="Wrong PIN", category_id=cat.id, pin_code="560001"
        )
        _setup_provider(
            email="p5@example.com", business_name="Busy", category_id=cat.id, availability_status="BUSY", active_job_count=1
        )

        cust_h = _auth_header(cust)
        v_id, cat_id, p1_id, p2_id = v.id, cat.id, p1.id, p2.id

    req_resp = client.post(
        "/api/v1/requests",
        headers=cust_h,
        json={
            "vehicle_id": v_id,
            "category_id": cat_id,
            "pin_code": "560038",
            "locality": "Indiranagar",
            "landmark": "Metro",
            "description": "Flat tyre",
        },
    )
    req_id = req_resp.get_json()["id"]

    matches_resp = client.get(f"/api/v1/requests/{req_id}/matches", headers=cust_h)
    assert matches_resp.status_code == 200
    items = matches_resp.get_json()["items"]
    assert [m["provider_id"] for m in items] == [p1_id, p2_id]
    assert items[0]["is_estimate"] is True
    assert items[0]["rating_avg"] is None  # < 3 reviews
    assert items[1]["rating_avg"] == 4.8


def test_rejection_keeps_pending_and_timeout_excludes_from_reselection(app, client):
    with app.app_context():
        cust = register_user(name="Cust", email="rt@example.com", phone="9000000002", password="Password123!")
        cat = ServiceCategory(name="Battery", description="Jump", requires_quotation=False)
        db.session.add(cat)
        db.session.flush()
        v = Vehicle(
            customer_id=cust.id, vehicle_type="FOUR_WHEELER", make="Tata", model="Nexon", registration_number="KA01BB2222"
        )
        db.session.add(v)
        db.session.flush()

        u1, p1 = _setup_provider(email="rp1@example.com", business_name="P1", category_id=cat.id, min_price=20000)
        u2, p2 = _setup_provider(email="rp2@example.com", business_name="P2", category_id=cat.id, min_price=30000)
        u3, p3 = _setup_provider(email="rp3@example.com", business_name="P3", category_id=cat.id, min_price=40000)

        cust_h = _auth_header(cust)
        u1_h, u2_h, u3_h = _auth_header(u1), _auth_header(u2), _auth_header(u3)
        v_id, cat_id = v.id, cat.id
        p1_id, p2_id, p3_id = p1.id, p2.id, p3.id

    req_id = client.post(
        "/api/v1/requests",
        headers=cust_h,
        json={
            "vehicle_id": v_id,
            "category_id": cat_id,
            "pin_code": "560038",
            "locality": "Indiranagar",
            "landmark": "CMH Road",
            "description": "Dead battery",
        },
    ).get_json()["id"]

    # Select P1 (with idempotency key)
    sel1 = client.post(
        f"/api/v1/requests/{req_id}/select-provider",
        headers={**cust_h, "Idempotency-Key": "sel-1"},
        json={"provider_id": p1_id},
    )
    assert sel1.status_code == 201
    # Replay same idempotency key -> same attempt, no duplicate
    sel1_dup = client.post(
        f"/api/v1/requests/{req_id}/select-provider",
        headers={**cust_h, "Idempotency-Key": "sel-1"},
        json={"provider_id": p1_id},
    )
    assert sel1_dup.status_code == 201
    assert sel1_dup.get_json()["id"] == sel1.get_json()["id"]

    # P2 cannot accept P1's offer (404)
    assert client.post(f"/api/v1/provider/requests/{req_id}/accept", headers=u2_h).status_code == 404

    # P1 rejects with reason -> request remains PENDING
    rej = client.post(
        f"/api/v1/provider/requests/{req_id}/reject",
        headers=u1_h,
        json={"reason": "Out of spare parts"},
    )
    assert rej.status_code == 200
    assert rej.get_json()["outcome"] == "REJECTED"
    assert client.get(f"/api/v1/requests/{req_id}", headers=cust_h).get_json()["status"] == "PENDING"

    # P1 is excluded from matches and cannot be re-selected
    match_ids = [m["provider_id"] for m in client.get(f"/api/v1/requests/{req_id}/matches", headers=cust_h).get_json()["items"]]
    assert p1_id not in match_ids
    assert client.post(
        f"/api/v1/requests/{req_id}/select-provider", headers=cust_h, json={"provider_id": p1_id}
    ).status_code == 409

    # Select P2, then simulate expiry
    sel2 = client.post(
        f"/api/v1/requests/{req_id}/select-provider", headers=cust_h, json={"provider_id": p2_id}
    )
    assert sel2.status_code == 201
    with app.app_context():
        att2 = db.session.get(ProviderAttempt, sel2.get_json()["id"])
        assert att2 is not None
        att2.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()

    # Lazy timeout expires P2's offer; P2 cannot accept (409) and is excluded from re-selection
    assert client.post(f"/api/v1/provider/requests/{req_id}/accept", headers=u2_h).status_code == 409
    match_ids_2 = [m["provider_id"] for m in client.get(f"/api/v1/requests/{req_id}/matches", headers=cust_h).get_json()["items"]]
    assert match_ids_2 == [p3_id]

    # Select P3 -> P3 accepts -> request becomes ACCEPTED, history written, active_job_count=1
    assert client.post(
        f"/api/v1/requests/{req_id}/select-provider", headers=cust_h, json={"provider_id": p3_id}
    ).status_code == 201
    acc = client.post(f"/api/v1/provider/requests/{req_id}/accept", headers=u3_h)
    assert acc.status_code == 200
    assert acc.get_json()["status"] == "ACCEPTED"
    assert acc.get_json()["assigned_provider_id"] == p3_id

    with app.app_context():
        p3_db = db.session.get(ProviderProfile, p3_id)
        assert p3_db is not None and p3_db.active_job_count == 1
        assert p3_db.availability_status == "BUSY"
        hist = db.session.query(RequestStatusHistory).filter(RequestStatusHistory.request_id == req_id).all()
        assert len(hist) == 1
        assert hist[0].old_status == "PENDING" and hist[0].new_status == "ACCEPTED"


def test_concurrent_acceptance_respects_max_active_jobs(tmp_path):
    """One provider has two offered requests and accepts both concurrently: only 1 succeeds."""
    db_file = tmp_path / "concurrent.db"
    cfg = {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}"}
    app = create_app("testing", config_overrides=cfg)

    with app.app_context():
        db.create_all()
        c = register_user(name="Cust", email="cc@example.com", phone="9000000001", password="Password123!")
        cat = ServiceCategory(name="Fuel", description="Fuel", requires_quotation=False)
        db.session.add(cat)
        db.session.flush()
        v = Vehicle(
            customer_id=c.id, vehicle_type="TWO_WHEELER", make="Bajaj", model="Pulsar", registration_number="KA01CC3333"
        )
        db.session.add(v)
        db.session.flush()

        pu, prov = _setup_provider(
            email="cp@example.com", business_name="SingleCap", category_id=cat.id, max_active_jobs=1
        )
        now = datetime.now(timezone.utc)
        r1 = BreakdownRequest(
            reference_number="RRQ-20261205-CONC01",
            customer_id=c.id,
            vehicle_id=v.id,
            category_id=cat.id,
            pin_code="560038",
            locality="Indiranagar",
            landmark="100ft",
            description="Out of fuel 1",
            status="PENDING",
        )
        r2 = BreakdownRequest(
            reference_number="RRQ-20261205-CONC02",
            customer_id=c.id,
            vehicle_id=v.id,
            category_id=cat.id,
            pin_code="560038",
            locality="Indiranagar",
            landmark="100ft",
            description="Out of fuel 2",
            status="PENDING",
        )
        db.session.add_all([r1, r2])
        db.session.flush()
        db.session.add_all(
            [
                ProviderAttempt(request_id=r1.id, provider_id=prov.id, outcome="OFFERED", offered_at=now, expires_at=now + timedelta(minutes=10)),
                ProviderAttempt(request_id=r2.id, provider_id=prov.id, outcome="OFFERED", offered_at=now, expires_at=now + timedelta(minutes=10)),
            ]
        )
        db.session.commit()
        r1_id, r2_id, prov_id, prov_user_id = r1.id, r2.id, prov.id, pu.id

    def _try_accept(req_id: int) -> int:
        thread_app = create_app("testing", config_overrides=cfg)
        with thread_app.app_context():
            from app.models.user import User

            u = db.session.get(User, prov_user_id)
            assert u is not None
            try:
                accept_attempt(provider_user=u, request_id=req_id)
                return 200
            except Exception as exc:
                return getattr(exc, "status_code", 500)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_try_accept, [r1_id, r2_id]))

    assert sorted(results) == [200, 409]

    with app.app_context():
        prov_db = db.session.get(ProviderProfile, prov_id)
        assert prov_db is not None
        assert prov_db.active_job_count == 1
        actual_active = (
            db.session.query(BreakdownRequest)
            .filter(
                BreakdownRequest.assigned_provider_id == prov_id,
                BreakdownRequest.status.in_(["ACCEPTED", "ON_THE_WAY", "WORK_STARTED"]),
            )
            .count()
        )
        assert prov_db.active_job_count == actual_active
