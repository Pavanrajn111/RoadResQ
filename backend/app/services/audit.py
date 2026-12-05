"""Audit logging service for administrative and security-critical events."""

from __future__ import annotations

import json
from typing import Any

from app.extensions import db
from app.models.audit import AuditLog


def log_audit(
    *,
    actor_user_id: int,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    metadata: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuditLog:
    """Record an immutable AuditLog entry."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        metadata_json=json.dumps(metadata or {}, default=str),
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    else:
        db.session.flush()
    return entry
