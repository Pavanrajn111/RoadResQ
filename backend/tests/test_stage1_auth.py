"""Stage 1 unit and integration tests: auth, Argon2id, JWT, RefreshSession, CSRF, RBAC, rate limit."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app import create_app
from app.errors import AppError
from app.extensions import db
from app.models.user import RefreshSession, User
from app.services.auth_service import (
    create_access_token,
    decode_access_token,
    hash_password,
    register_user,
    verify_password,
)
from app.services.authz import require_owner_or_assigned
from app.services.validators import validate_register_payload


# ---------------------------------------------------------------------------
# Unit Tests
# ---------------------------------------------------------------------------


def test_argon2id_hash_and_verify():
    pw_hash = hash_password("SecurePass99!")
    assert pw_hash.startswith("$argon2id$")
    assert verify_password(pw_hash, "SecurePass99!") is True
    assert verify_password(pw_hash, "WrongPass") is False
    assert verify_password("not-a-valid-hash", "SecurePass99!") is False


def test_register_validator_rejects_admin_role_and_bad_inputs():
    with pytest.raises(AppError) as exc:
        validate_register_payload(
            {
                "name": "Bad Actor",
                "email": "bad@example.com",
                "phone": "9876543210",
                "password": "StrongPassword123",
                "role": "ADMIN",
            }
        )
    assert exc.value.status_code == 422
    assert "role" in exc.value.fields

    with pytest.raises(AppError) as exc2:
        validate_register_payload(
            {
                "name": "A",
                "email": "not-an-email",
                "phone": "123",
                "password": "short",
            }
        )
    assert exc2.value.status_code == 422
    assert {"name", "email", "phone", "password"} <= set(exc2.value.fields.keys())


def test_jwt_access_token_roundtrip_and_expiry(app):
    with app.app_context():
        user = register_user(
            name="Asha",
            email="asha@example.com",
            phone="9876543210",
            password="Password123!",
        )
        token, expires_in = create_access_token(user)
        assert expires_in == 900
        payload = decode_access_token(token)
        assert payload["sub"] == str(user.id)
        assert payload["role"] == "CUSTOMER"

        app.config["ACCESS_TOKEN_EXPIRES"] = timedelta(seconds=-5)
        expired_token, _ = create_access_token(user)
        with pytest.raises(AppError) as exc:
            decode_access_token(expired_token)
        assert exc.value.code == "TOKEN_EXPIRED"


def test_require_owner_or_assigned_returns_404_for_unauthorized(app):
    with app.app_context():
        owner = register_user(name="Owner", email="owner@example.com", phone="9000000001", password="Password123!")
        other = register_user(name="Other", email="other@example.com", phone="9000000002", password="Password123!")
        provider = register_user(
            name="Prov", email="prov@example.com", phone="9000000003", password="Password123!", role="PROVIDER"
        )
        admin = User(
            name="Admin",
            email="admin@example.com",
            phone="9000000004",
            password_hash=hash_password("Password123!"),
            role="ADMIN",
            account_status="ACTIVE",
        )
        db.session.add(admin)
        db.session.commit()

        assert require_owner_or_assigned(owner_user_id=owner.id, assigned_provider_user_id=provider.id, user=owner) == owner
        assert require_owner_or_assigned(owner_user_id=owner.id, assigned_provider_user_id=provider.id, user=provider) == provider
        assert require_owner_or_assigned(owner_user_id=owner.id, assigned_provider_user_id=provider.id, user=admin) == admin

        with pytest.raises(AppError) as exc:
            require_owner_or_assigned(owner_user_id=owner.id, assigned_provider_user_id=provider.id, user=other)
        assert exc.value.status_code == 404


# ---------------------------------------------------------------------------
# Integration Tests: API v1 Auth & Token Family Rotation
# ---------------------------------------------------------------------------


def test_api_register_duplicate_email_and_role_rejection(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Asha Rao",
            "email": "Asha@Example.com",
            "phone": "9876543210",
            "password": "Password123!",
        },
    )
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["user"]["email"] == "asha@example.com"
    assert data["user"]["role"] == "CUSTOMER"
    assert "password_hash" not in data["user"]
    assert data["access_token"]
    assert data["refresh_token"]

    # Duplicate email -> 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Asha Two",
            "email": "asha@example.com",
            "phone": "9876543211",
            "password": "Password123!",
        },
    )
    assert dup.status_code == 409
    assert dup.get_json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"

    # Attempted ADMIN self-registration -> 422
    admin_reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Sneaky",
            "email": "sneaky@example.com",
            "phone": "9876543212",
            "password": "Password123!",
            "role": "ADMIN",
        },
    )
    assert admin_reg.status_code == 422


def test_api_login_and_me_protected(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "name": "Ravi",
            "email": "ravi@example.com",
            "phone": "9876543210",
            "password": "Password123!",
        },
    )

    # Unauthenticated /auth/me -> 401
    assert client.get("/api/v1/auth/me").status_code == 401

    # Wrong password -> 401
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "ravi@example.com", "password": "WrongPassword"},
    )
    assert bad.status_code == 401

    # Valid login -> 200
    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "ravi@example.com", "password": "Password123!"},
    )
    assert ok.status_code == 200
    token = ok.get_json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.get_json()["email"] == "ravi@example.com"


def test_refresh_token_rotation_and_reuse_revokes_family(app, client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Mobile User",
            "email": "mobile@example.com",
            "phone": "9876543210",
            "password": "Password123!",
        },
    )
    rt1 = reg.get_json()["refresh_token"]

    # Ensure plaintext refresh token is NEVER stored in DB
    with app.app_context():
        sessions = db.session.query(RefreshSession).all()
        assert len(sessions) == 1
        assert sessions[0].token_hash != rt1

    # Rotate rt1 -> rt2
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert r2.status_code == 200
    rt2 = r2.get_json()["refresh_token"]
    assert rt2 != rt1

    # Replay rt1 (reuse attack!) -> 401 and entire family revoked
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert replay.status_code == 401
    assert replay.get_json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

    # Now even rt2 in the same family must be rejected
    after_revocation = client.post("/api/v1/auth/refresh", json={"refresh_token": rt2})
    assert after_revocation.status_code == 401


def test_api_logout_revokes_refresh_token(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Logout User",
            "email": "logout@example.com",
            "phone": "9876543210",
            "password": "Password123!",
        },
    )
    rt = reg.get_json()["refresh_token"]
    out = client.post("/api/v1/auth/logout", json={"refresh_token": rt})
    assert out.status_code == 200

    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert reuse.status_code == 401


# ---------------------------------------------------------------------------
# Integration Tests: Web Session, Role Dashboards, CSRF, Rate Limit
# ---------------------------------------------------------------------------


def test_web_login_and_role_restrictions(app, client):
    with app.app_context():
        register_user(
            name="Cust", email="cust@example.com", phone="9000000001", password="Password123!", role="CUSTOMER"
        )
        register_user(
            name="Prov", email="prov@example.com", phone="9000000002", password="Password123!", role="PROVIDER"
        )

    # Unauthenticated redirect to /login
    unauth = client.get("/customer/dashboard")
    assert unauth.status_code == 302
    assert "/login" in unauth.headers["Location"]

    # Login as customer
    login_resp = client.post(
        "/login",
        data={"email": "cust@example.com", "password": "Password123!"},
        follow_redirects=False,
    )
    assert login_resp.status_code == 302
    assert "/customer/dashboard" in login_resp.headers["Location"]

    assert client.get("/customer/dashboard").status_code == 200
    assert client.get("/provider/dashboard").status_code == 403
    assert client.get("/admin/dashboard").status_code == 403


def test_web_csrf_enforced_when_enabled():
    app = create_app("testing")
    app.config["WTF_CSRF_ENABLED"] = True
    with app.app_context():
        db.create_all()
        register_user(name="Csrf", email="csrf@example.com", phone="9000000001", password="Password123!")
        test_client = app.test_client()

        # POST without CSRF token -> 403
        bad = test_client.post("/login", data={"email": "csrf@example.com", "password": "Password123!"})
        assert bad.status_code == 403

        # Fetch login page to get CSRF token in session
        page = test_client.get("/login").get_data(as_text=True)
        marker = 'name="csrf_token" value="'
        start = page.index(marker) + len(marker)
        end = page.index('"', start)
        token = page[start:end]

        ok = test_client.post(
            "/login",
            data={"email": "csrf@example.com", "password": "Password123!", "csrf_token": token},
        )
        assert ok.status_code == 302
        db.session.remove()
        db.drop_all()


def test_login_rate_limiting_returns_429():
    app = create_app(
        "testing",
        config_overrides={"RATELIMIT_ENABLED": True, "LOGIN_RATE_LIMIT": "2 per minute"},
    )
    with app.app_context():
        db.create_all()
        test_client = app.test_client()
        for _ in range(2):
            r = test_client.post("/api/v1/auth/login", json={"email": "a@b.com", "password": "wrong"})
            assert r.status_code == 401
        r3 = test_client.post("/api/v1/auth/login", json={"email": "a@b.com", "password": "wrong"})
        assert r3.status_code == 429
        assert r3.get_json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        db.session.remove()
        db.drop_all()
