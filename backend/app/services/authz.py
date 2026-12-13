"""Authorisation helpers: authentication, role checks (403), and ownership checks (404)."""

from __future__ import annotations

from functools import wraps

from flask import g, redirect, request, session, url_for

from app.errors import AppError
from app.extensions import db
from app.models.user import User
from app.services.auth_service import decode_access_token


def _is_api_request() -> bool:
    return request.path.startswith("/api/")


def get_current_user() -> User | None:
    """Resolve the current authenticated active User from Bearer JWT or web session."""
    if hasattr(request, "_cached_current_user"):
        return getattr(request, "_cached_current_user")

    user: User | None = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        payload = decode_access_token(token)
        user = db.session.get(User, int(payload["sub"]))
        if user is not None and payload.get("ver", 0) != user.auth_version:
            user = None
    elif "user_id" in session:
        user = db.session.get(User, int(session["user_id"]))
        if user is not None and session.get("auth_version") != user.auth_version:
            session.clear()
            user = None

    if user is not None and user.account_status != "ACTIVE":
        user = None

    setattr(request, "_cached_current_user", user)
    return user


def require_auth(fn):
    """Ensure the caller is authenticated (401 for API, redirect for web)."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if user is None:
            if _is_api_request():
                raise AppError("UNAUTHORIZED", "Authentication required.", 401)
            return redirect(url_for("web.login"))
        return fn(*args, **kwargs)

    return wrapper


def require_role(*roles: str):
    """Ensure the authenticated caller has one of the allowed roles (403 on mismatch)."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if user is None:
                if _is_api_request():
                    raise AppError("UNAUTHORIZED", "Authentication required.", 401)
                return redirect(url_for("web.login"))

            if user.role not in roles:
                raise AppError(
                    "FORBIDDEN",
                    "You do not have permission to perform this action.",
                    403,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def require_owner_or_assigned(
    *,
    owner_user_id: int,
    assigned_provider_user_id: int | None = None,
    allow_admin: bool = True,
    user: User | None = None,
) -> User:
    """Verify resource ownership or assignment; raise 404 to prevent record enumeration."""
    actor = user or get_current_user()
    if actor is None:
        raise AppError("UNAUTHORIZED", "Authentication required.", 401)

    if allow_admin and actor.role == "ADMIN":
        return actor
    if actor.id == owner_user_id:
        return actor
    if assigned_provider_user_id is not None and actor.id == assigned_provider_user_id:
        return actor

    raise AppError("NOT_FOUND", "Resource not found.", 404)
