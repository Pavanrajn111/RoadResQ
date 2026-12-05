"""In-app Notification service (Stage U6)."""

from __future__ import annotations

from sqlalchemy import update

from app.errors import AppError
from app.extensions import db
from app.models.notification import Notification


def create_notification(
    *,
    user_id: int,
    event_type: str,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    commit: bool = False,
) -> Notification:
    """Create a database-backed in-app notification in the current transaction."""
    notif = Notification(
        user_id=user_id,
        event_type=event_type,
        title=title[:120],
        message=message[:255],
        entity_type=entity_type,
        entity_id=entity_id,
        is_read=False,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    else:
        db.session.flush()
    return notif


def get_unread_count(user_id: int) -> int:
    return (
        db.session.query(Notification.id)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .count()
    )


def mark_one_read(user_id: int, notification_id: int) -> Notification:
    notif = db.session.get(Notification, notification_id)
    if notif is None or notif.user_id != user_id:
        raise AppError("NOT_FOUND", "Notification not found.", 404)
    notif.is_read = True
    db.session.commit()
    return notif


def mark_all_read(user_id: int) -> int:
    res = db.session.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.session.commit()
    return res.rowcount or 0
