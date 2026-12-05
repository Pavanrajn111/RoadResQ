"""Lightweight CSRF protection for cookie-authenticated web forms."""

from __future__ import annotations

import hmac
import secrets

from flask import current_app, request, session

from app.errors import AppError


def get_csrf_token() -> str:
    """Return the per-session CSRF token, creating one if absent."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validate_csrf_token() -> None:
    """Validate the submitted CSRF token on state-changing web requests."""
    if not current_app.config.get("WTF_CSRF_ENABLED", True):
        return

    expected = session.get("_csrf_token") or ""
    submitted = (
        request.form.get("csrf_token")
        or request.headers.get("X-CSRF-Token")
        or ""
    )
    if not expected or not submitted or not hmac.compare_digest(expected, submitted):
        raise AppError("CSRF_INVALID", "Invalid or missing CSRF token.", 403)
