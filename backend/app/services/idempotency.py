"""Idempotency service: per-user, per-operation key deduplication and conflict detection."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from app.errors import AppError
from app.extensions import db
from app.models.request import IdempotencyRecord


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def compute_request_hash(payload: dict[str, Any]) -> str:
    """Return a deterministic SHA-256 hex digest of a request payload."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def check_idempotency(
    *,
    user_id: int,
    operation: str,
    key: str | None,
    request_hash: str,
) -> tuple[int, dict[str, Any]] | None:
    """Return stored (status, body) on exact replay, or raise 409 on payload mismatch."""
    if not key:
        return None

    clean_key = key.strip()
    if not clean_key or len(clean_key) > 128:
        raise AppError(
            "VALIDATION_ERROR",
            "Idempotency-Key must be between 1 and 128 characters.",
            422,
            {"idempotency_key": ["Must be 1 to 128 characters."]},
        )

    record = (
        db.session.query(IdempotencyRecord)
        .filter(
            IdempotencyRecord.user_id == user_id,
            IdempotencyRecord.operation == operation,
            IdempotencyRecord.idempotency_key == clean_key,
        )
        .first()
    )
    if record is None:
        return None

    if _ensure_utc(record.expires_at) <= _utcnow():
        db.session.delete(record)
        db.session.flush()
        return None

    if record.request_hash != request_hash:
        raise AppError(
            "IDEMPOTENCY_CONFLICT",
            "Idempotency key was already used with a different request payload.",
            409,
        )

    return record.response_status, json.loads(record.response_body)


def store_idempotency(
    *,
    user_id: int,
    operation: str,
    key: str | None,
    request_hash: str,
    response_status: int,
    response_body: dict[str, Any],
    ttl_hours: int = 24,
) -> None:
    """Stage an IdempotencyRecord in the current database transaction."""
    if not key:
        return

    now = _utcnow()
    record = IdempotencyRecord(
        user_id=user_id,
        operation=operation,
        idempotency_key=key.strip(),
        request_hash=request_hash,
        response_status=response_status,
        response_body=json.dumps(response_body, default=str),
        created_at=now,
        expires_at=now + timedelta(hours=ttl_hours),
    )
    db.session.add(record)
    db.session.flush()
