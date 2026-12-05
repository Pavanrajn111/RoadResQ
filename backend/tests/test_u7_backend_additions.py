"""Stage U7 tests: admin user/provider list APIs, customer emergency_contact, and extended seed idempotency."""

from __future__ import annotations

from app.extensions import db
from app.models.notification import Notification
from app.models.provider import ProviderProfile
from app.models.request import BreakdownRequest, ProviderAttempt, Quotation, Review
from app.models.user import User
from app.services.auth_service import hash_password, issue_token_pair, register_user
from scripts.seed import seed_data


def _auth(user):
    return {"Authorization": f"Bearer {issue_token_pair(user)['access_token']}"}


def test_admin_users_and_providers_list_endpoints(app, client):
    with app.app_context():
        cust = register_user(name="U7 Cust", email="u7c@example.com", phone="9000000701", password="Password123!")
        prov_u = register_user(name="U7 Prov", email="u7p@example.com", phone="9000000702", password="Password123!", role="PROVIDER")
        admin = User(
            name="U7 Admin",
            email="u7a@example.com",
            phone="9000000703",
            password_hash=hash_password("Password123!"),
            role="ADMIN",
        )
        db.session.add(admin)
        db.session.flush()
        db.session.add(
            ProviderProfile(
                user_id=prov_u.id,
                business_name="U7 Koramangala Rescue",
                address="Koramangala 4th Block",
                verification_status="PENDING_VERIFICATION",
                availability_status="AVAILABLE",
            )
        )
        db.session.commit()

        ch, ph, ah = _auth(cust), _auth(prov_u), _auth(admin)

    # Non-admins must receive 403
    assert client.get("/api/v1/admin/users", headers=ch).status_code == 403
    assert client.get("/api/v1/admin/users", headers=ph).status_code == 403
    assert client.get("/api/v1/admin/providers", headers=ch).status_code == 403
    assert client.get("/api/v1/admin/providers", headers=ph).status_code == 403

    # Admin lists users with role filter and search
    res_all = client.get("/api/v1/admin/users?per_page=2&page=1", headers=ah)
    assert res_all.status_code == 200
    body_all = res_all.get_json()
    assert len(body_all["items"]) == 2
    assert body_all["pagination"]["total"] == 3

    res_role = client.get("/api/v1/admin/users?role=PROVIDER", headers=ah)
    assert res_role.status_code == 200
    assert res_role.get_json()["pagination"]["total"] == 1
    assert res_role.get_json()["items"][0]["email"] == "u7p@example.com"

    res_search = client.get("/api/v1/admin/users?q=U7+Cust", headers=ah)
    assert res_search.status_code == 200
    assert res_search.get_json()["pagination"]["total"] == 1

    # Admin lists providers with verification_status filter and search
    res_prov = client.get("/api/v1/admin/providers?verification_status=PENDING_VERIFICATION&q=Koramangala", headers=ah)
    assert res_prov.status_code == 200
    prov_body = res_prov.get_json()
    assert prov_body["pagination"]["total"] == 1
    assert prov_body["items"][0]["business_name"] == "U7 Koramangala Rescue"

    res_prov_approved = client.get("/api/v1/admin/providers?verification_status=APPROVED", headers=ah)
    assert res_prov_approved.status_code == 200
    assert res_prov_approved.get_json()["pagination"]["total"] == 0


def test_customer_emergency_contact_api_and_web(app, client):
    with app.app_context():
        cust = register_user(name="U7 Emergency", email="u7ec@example.com", phone="9000000704", password="Password123!")
        ch = _auth(cust)

    # Initially null
    me_res = client.get("/api/v1/me", headers=ch)
    assert me_res.status_code == 200
    assert me_res.get_json()["emergency_contact"] is None

    # Update via API
    put_res = client.put(
        "/api/v1/me",
        headers=ch,
        json={"emergency_contact": "+91 9876543210", "preferred_area": "Koramangala"},
    )
    assert put_res.status_code == 200
    assert put_res.get_json()["emergency_contact"] == "+91 9876543210"

    # Update via web /customer/profile
    login_res = client.post(
        "/login",
        data={"email": "u7ec@example.com", "password": "Password123!"},
        follow_redirects=False,
    )
    assert login_res.status_code in (302, 303)

    prof_post = client.post(
        "/customer/profile",
        data={
            "name": "U7 Emergency Updated",
            "phone": "9000000704",
            "preferred_area": "Indiranagar",
            "emergency_contact": "9988776655",
        },
        follow_redirects=True,
    )
    assert prof_post.status_code == 200
    assert b"9988776655" in prof_post.data


def test_extended_seed_data_is_idempotent(app):
    with app.app_context():
        seed_data()
        seed_data()

        assert BreakdownRequest.query.count() == 4
        assert ProviderAttempt.query.count() == 5
        assert Quotation.query.count() == 2
        assert Review.query.count() == 1
        assert Notification.query.count() == 4
