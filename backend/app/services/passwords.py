"""Password change and single-use email reset workflows."""

from __future__ import annotations

import hashlib
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from flask import current_app, url_for
from sqlalchemy import update

from app.errors import AppError
from app.extensions import db
from app.models.user import PasswordResetToken, RefreshSession, User
from app.services.auth_service import hash_password, verify_password
from app.services.validators import normalize_email


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def build_password_reset_link(token: str) -> str:
    """Build reset links from a configured public origin outside development."""
    path = url_for("web.reset_password_page", token=token)
    public_base_url = current_app.config.get("PUBLIC_BASE_URL")
    if public_base_url:
        return f"{str(public_base_url).rstrip('/')}{path}"
    return url_for("web.reset_password_page", token=token, _external=True)


def _mail_settings() -> tuple[str, int, str, str, str]:
    host = current_app.config.get("SMTP_HOST", "")
    sender = current_app.config.get("SMTP_SENDER", "")
    if not host or not sender:
        raise AppError(
            "PASSWORD_RESET_UNAVAILABLE",
            "Password reset email is not configured. Contact support or try again later.",
            503,
        )
    return (
        host,
        int(current_app.config["SMTP_PORT"]),
        current_app.config.get("SMTP_USERNAME", ""),
        current_app.config.get("SMTP_PASSWORD", ""),
        sender,
    )


def _send_reset_email(
    *, email: str, link: str, settings: tuple[str, int, str, str, str], expires_minutes: int
) -> None:
    host, port, username, password, sender = settings
    message = EmailMessage()
    message["Subject"] = "Reset your RoadResQ password"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        "Use this one-time link to reset your RoadResQ password. "
        f"It expires in {expires_minutes} minutes. If you did not request this, ignore this email.\n\n"
        f"{link}\n"
    )
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        smtp.starttls()
        if username:
            smtp.login(username, password)
        smtp.send_message(message)


def request_password_reset(email: str, reset_link_builder) -> None:
    """Send a generic-response reset email, keeping account existence undisclosed."""
    settings = _mail_settings()
    clean_email = normalize_email(email)
    user = db.session.query(User).filter(User.email == clean_email).first()
    if user is None or user.account_status != "ACTIVE":
        return

    raw_token = secrets.token_urlsafe(32)
    now = _utcnow()
    minutes = int(current_app.config["PASSWORD_RESET_TOKEN_MINUTES"])
    row = PasswordResetToken(
        user_id=user.id,
        token_hash=_token_digest(raw_token),
        expires_at=now + timedelta(minutes=minutes),
        created_at=now,
    )
    db.session.add(row)
    db.session.flush()
    link = reset_link_builder(raw_token)
    try:
        _send_reset_email(
            email=user.email,
            link=link,
            settings=settings,
            expires_minutes=minutes,
        )
    except (OSError, smtplib.SMTPException) as exc:
        db.session.rollback()
        current_app.logger.exception("Password reset email delivery failed")
        raise AppError(
            "PASSWORD_RESET_DELIVERY_FAILED",
            "Unable to deliver the password reset email right now. Please try again later.",
            503,
        ) from exc
    db.session.commit()


def reset_password(*, token: str, new_password: str) -> None:
    """Consume an unexpired reset token and revoke all prior sessions."""
    row = (
        db.session.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == _token_digest(token))
        .with_for_update()
        .first()
    )
    now = _utcnow()
    if row is None or row.used_at is not None:
        raise AppError("INVALID_RESET_TOKEN", "This password reset link is invalid or already used.", 400)
    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise AppError("RESET_TOKEN_EXPIRED", "This password reset link has expired.", 400)

    user = db.session.get(User, row.user_id)
    if user is None or user.account_status != "ACTIVE":
        raise AppError("INVALID_RESET_TOKEN", "This password reset link is no longer valid.", 400)
    user.password_hash = hash_password(new_password)
    user.auth_version += 1
    row.used_at = now
    db.session.execute(
        update(RefreshSession)
        .where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.id != row.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    db.session.commit()


def change_password(*, user: User, current_password: str, new_password: str) -> None:
    """Change a signed-in user's password and invalidate every prior session."""
    if not verify_password(user.password_hash, current_password):
        raise AppError("INVALID_CURRENT_PASSWORD", "Current password is incorrect.", 422)
    if current_password == new_password:
        raise AppError("PASSWORD_UNCHANGED", "Choose a password different from your current one.", 422)

    user.password_hash = hash_password(new_password)
    user.auth_version += 1
    now = _utcnow()
    db.session.execute(
        update(RefreshSession)
        .where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.session.commit()
