"""Authentication service: Argon2id passwords, JWT access tokens, and rotating RefreshSessions."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from flask import current_app
from sqlalchemy import update

from app.errors import AppError
from app.extensions import db
from app.models.user import RefreshSession, User

_password_hasher = PasswordHasher()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def hash_refresh_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a raw refresh token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def register_user(
    *,
    name: str,
    email: str,
    phone: str,
    password: str,
    role: str = "CUSTOMER",
) -> User:
    """Create a new CUSTOMER or PROVIDER user after checking email uniqueness."""
    if role not in {"CUSTOMER", "PROVIDER"}:
        raise AppError("VALIDATION_ERROR", "Invalid registration role.", 422, {"role": ["Must be CUSTOMER or PROVIDER."]})

    existing = db.session.query(User.id).filter(User.email == email).first()
    if existing is not None:
        raise AppError(
            "EMAIL_ALREADY_EXISTS",
            "An account with this email already exists.",
            409,
            {"email": ["Email is already registered."]},
        )

    user = User(
        name=name,
        email=email,
        phone=phone,
        password_hash=hash_password(password),
        role=role,
        account_status="ACTIVE",
    )
    db.session.add(user)
    db.session.commit()
    return user


def authenticate_user(email: str, password: str) -> User:
    """Verify credentials and return the active User."""
    user = db.session.query(User).filter(User.email == email).first()
    if user is None or not verify_password(user.password_hash, password):
        raise AppError("INVALID_CREDENTIALS", "Invalid email or password.", 401)

    if user.account_status != "ACTIVE":
        raise AppError("ACCOUNT_INACTIVE", "This account is suspended or deactivated.", 403)

    return user


def create_access_token(user: User) -> tuple[str, int]:
    """Create a short-lived JWT access token and return (token, expires_in_seconds)."""
    now = _utcnow()
    expires_delta = current_app.config["ACCESS_TOKEN_EXPIRES"]
    exp = now + expires_delta
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "ver": user.auth_version,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")
    return token, int(expires_delta.total_seconds())


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            current_app.config["JWT_SECRET_KEY"],
            algorithms=["HS256"],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError("TOKEN_EXPIRED", "Access token has expired.", 401) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError("INVALID_TOKEN", "Invalid access token.", 401) from exc

    if payload.get("type") != "access" or not payload.get("sub"):
        raise AppError("INVALID_TOKEN", "Invalid access token.", 401)
    return payload


def issue_refresh_session(
    user_id: int,
    family_id: str | None = None,
    *,
    commit: bool = True,
) -> tuple[RefreshSession, str]:
    """Create a new RefreshSession storing only the SHA-256 hash of the token."""
    raw_token = secrets.token_urlsafe(48)
    now = _utcnow()
    expires_at = now + current_app.config["REFRESH_TOKEN_EXPIRES"]
    session_row = RefreshSession(
        user_id=user_id,
        family_id=family_id or str(uuid.uuid4()),
        token_hash=hash_refresh_token(raw_token),
        expires_at=expires_at,
        created_at=now,
    )
    db.session.add(session_row)
    if commit:
        db.session.commit()
    else:
        db.session.flush()
    return session_row, raw_token


def issue_token_pair(user: User) -> dict:
    """Issue both an access token and a new refresh token family for a user."""
    access_token, expires_in = create_access_token(user)
    _, refresh_token = issue_refresh_session(user.id)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "user": user.to_dict(),
    }


def rotate_refresh_session(raw_token: str) -> dict:
    """Rotate a refresh token; revoke the entire family if an old token is reused."""
    token_hash = hash_refresh_token(raw_token)
    existing = (
        db.session.query(RefreshSession)
        .filter(RefreshSession.token_hash == token_hash)
        .first()
    )
    if existing is None:
        raise AppError("INVALID_REFRESH_TOKEN", "Invalid refresh token.", 401)

    now = _utcnow()

    # Reuse detection: if this token was already revoked/rotated, revoke the whole family
    if existing.revoked_at is not None:
        db.session.execute(
            update(RefreshSession)
            .where(
                RefreshSession.family_id == existing.family_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        db.session.commit()
        raise AppError(
            "REFRESH_TOKEN_REUSED",
            "Refresh token reuse detected. Session family has been revoked.",
            401,
        )

    if _ensure_utc(existing.expires_at) <= now:
        existing.revoked_at = now
        db.session.commit()
        raise AppError("REFRESH_TOKEN_EXPIRED", "Refresh token has expired.", 401)

    user = db.session.get(User, existing.user_id)
    if user is None or user.account_status != "ACTIVE":
        existing.revoked_at = now
        db.session.commit()
        raise AppError("ACCOUNT_INACTIVE", "Account is not active.", 403)

    new_session, new_raw_token = issue_refresh_session(
        user.id,
        family_id=existing.family_id,
        commit=False,
    )
    existing.revoked_at = now
    existing.replaced_by_id = new_session.id
    db.session.commit()

    access_token, expires_in = create_access_token(user)
    return {
        "access_token": access_token,
        "refresh_token": new_raw_token,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "user": user.to_dict(),
    }


def revoke_refresh_session(raw_token: str) -> None:
    """Revoke a single refresh session if present."""
    if not raw_token:
        return
    token_hash = hash_refresh_token(raw_token)
    existing = (
        db.session.query(RefreshSession)
        .filter(RefreshSession.token_hash == token_hash)
        .first()
    )
    if existing is not None and existing.revoked_at is None:
        existing.revoked_at = _utcnow()
        db.session.commit()
