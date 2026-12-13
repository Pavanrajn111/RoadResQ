"""Central request StatusMachine, transition table, cancellation, and capacity release."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import current_app
from sqlalchemy import text, update

from app.errors import AppError
from app.extensions import db
from app.models.provider import ProviderProfile
from app.models.request import BreakdownRequest, ProviderAttempt, Quotation, RequestStatusHistory
from app.models.user import User
from app.services.audit import log_audit
from app.services.idempotency import check_idempotency, compute_request_hash, store_idempotency
from app.services.notifications import create_notification

# Central transition table: (old_status, new_status) -> allowed actor roles
ALLOWED_TRANSITIONS: dict[tuple[str, str], set[str]] = {
    ("PENDING", "CANCELLED"): {"CUSTOMER", "ADMIN"},
    ("ACCEPTED", "ON_THE_WAY"): {"PROVIDER"},
    ("ACCEPTED", "CANCELLED"): {"CUSTOMER", "ADMIN"},
    ("ON_THE_WAY", "WORK_STARTED"): {"PROVIDER"},
    ("ON_THE_WAY", "CANCELLED"): {"CUSTOMER", "ADMIN"},
    ("WORK_STARTED", "COMPLETED"): {"PROVIDER"},
    ("WORK_STARTED", "CANCELLED"): {"ADMIN"},
}

TERMINAL_STATUSES = {"COMPLETED", "CANCELLED"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _release_provider_capacity(provider_id: int, now: datetime) -> None:
    """Decrement active_job_count and restore AVAILABLE when below max_active_jobs."""
    db.session.execute(
        text(
            """
            UPDATE provider_profiles
            SET active_job_count = CASE
                    WHEN active_job_count > 0 THEN active_job_count - 1
                    ELSE 0
                END,
                availability_status = CASE
                    WHEN verification_status = 'APPROVED'
                         AND availability_status = 'BUSY'
                         AND (active_job_count - 1) < max_active_jobs
                    THEN 'AVAILABLE'
                    ELSE availability_status
                END,
                updated_at = :now
            WHERE id = :pid
            """
        ),
        {"pid": provider_id, "now": now},
    )


def transition_request_status(
    *,
    actor: User,
    request_id: int,
    target_status: str,
    note: str | None = None,
    idempotency_key: str | None = None,
) -> tuple[int, dict]:
    """Execute a validated StatusMachine transition and write RequestStatusHistory atomically."""
    new_status = (target_status or "").strip().upper()
    op = f"status_{new_status.lower()}"
    req_hash = compute_request_hash({"request_id": request_id, "status": new_status, "note": note or ""})

    cached = check_idempotency(
        user_id=actor.id, operation=op, key=idempotency_key, request_hash=req_hash
    )
    if cached is not None:
        return cached

    req = db.session.get(BreakdownRequest, request_id)
    if req is None:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)

    # Authorization: only owning customer, assigned provider, or admin may interact
    assigned_provider: ProviderProfile | None = None
    if req.assigned_provider_id is not None:
        assigned_provider = db.session.get(ProviderProfile, req.assigned_provider_id)

    is_owner = actor.id == req.customer_id
    is_assigned_provider = assigned_provider is not None and actor.id == assigned_provider.user_id
    is_admin = actor.role == "ADMIN"

    if not (is_owner or is_assigned_provider or is_admin):
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)

    old_status = req.status
    if new_status == "CANCELLED" and old_status == "WORK_STARTED":
        raise AppError(
            "CANCELLATION_BLOCKED",
            "Requests cannot be cancelled after work has started; contact support for resolution.",
            409,
        )
    allowed_roles = ALLOWED_TRANSITIONS.get((old_status, new_status))
    if allowed_roles is None:
        raise AppError(
            "ILLEGAL_STATUS_TRANSITION",
            f"Cannot transition request from {old_status} to {new_status}.",
            409,
        )

    if actor.role not in allowed_roles:
        raise AppError(
            "FORBIDDEN",
            f"Role {actor.role} cannot transition request from {old_status} to {new_status}.",
            403,
        )

    clean_note = (note or "").strip()
    if new_status == "CANCELLED" and len(clean_note) < 2:
        raise AppError(
            "VALIDATION_ERROR",
            "A cancellation reason of at least 2 characters is required.",
            422,
            {"note": ["Enter a cancellation reason."]},
        )
    if new_status == "CANCELLED" and len(clean_note) > 255:
        raise AppError(
            "VALIDATION_ERROR",
            "Cancellation reason must be at most 255 characters.",
            422,
            {"note": ["Reason must be at most 255 characters."]},
        )

    if old_status in {"ACCEPTED", "ON_THE_WAY"} and new_status == "CANCELLED" and not current_app.config.get(
        "ALLOW_PROVIDER_OR_ADMIN_CANCEL_AFTER_ACCEPT", True
    ):
        raise AppError(
            "CANCELLATION_BLOCKED",
            "Cancellation after acceptance is disabled by policy.",
            409,
        )

    # Enforce quotation requirement before WORK_STARTED
    if new_status == "WORK_STARTED" and req.category and req.category.requires_quotation:
        accepted_q = (
            db.session.query(Quotation.id)
            .filter(Quotation.request_id == req.id, Quotation.status == "ACCEPTED")
            .first()
        )
        if accepted_q is None:
            raise AppError(
                "QUOTATION_REQUIRED",
                "Customer must accept a quotation before work can start for this category.",
                409,
            )

    now = _utcnow()
    res = db.session.execute(
        update(BreakdownRequest)
        .where(BreakdownRequest.id == req.id, BreakdownRequest.status == old_status)
        .values(status=new_status, updated_at=now)
    )
    if res.rowcount != 1:
        db.session.rollback()
        raise AppError("CONCURRENT_MODIFICATION", "Request status changed concurrently.", 409)

    if new_status == "CANCELLED":
        db.session.execute(
            update(ProviderAttempt)
            .where(
                ProviderAttempt.request_id == req.id,
                ProviderAttempt.outcome.in_(["OFFERED", "ACCEPTED"]),
            )
            .values(outcome="CANCELLED", responded_at=now, updated_at=now)
        )

    # A conditional request transition ensures this capacity is released only once.
    if req.assigned_provider_id is not None and (
        new_status == "COMPLETED" or new_status == "CANCELLED"
    ):
        _release_provider_capacity(req.assigned_provider_id, now)

    db.session.add(
        RequestStatusHistory(
            request_id=req.id,
            old_status=old_status,
            new_status=new_status,
            actor_user_id=actor.id,
            note=clean_note[:255] or None,
            created_at=now,
        )
    )

    if is_admin:
        log_audit(
            actor_user_id=actor.id,
            action=f"ADMIN_STATUS_{new_status}",
            entity_type="BreakdownRequest",
            entity_id=req.id,
            metadata={"old_status": old_status, "new_status": new_status, "note": note},
            commit=False,
        )

    db.session.expire_all()
    updated_req = db.session.get(BreakdownRequest, request_id)
    assert updated_req is not None
    body = updated_req.to_dict()

    if actor.id != updated_req.customer_id:
        create_notification(
            user_id=updated_req.customer_id,
            event_type="SERVICE_COMPLETED" if new_status == "COMPLETED" else "REQUEST_STATUS_CHANGED",
            title=f"Request {new_status.replace('_', ' ').title()}",
            message=f"Request {updated_req.reference_number} is now {new_status}.",
            entity_type="BreakdownRequest",
            entity_id=updated_req.id,
            commit=False,
        )

    store_idempotency(
        user_id=actor.id,
        operation=op,
        key=idempotency_key,
        request_hash=req_hash,
        response_status=200,
        response_body=body,
    )
    db.session.commit()
    return 200, body


def withdraw_assignment(
    *,
    actor: User,
    request_id: int,
    note: str,
) -> tuple[int, dict]:
    """Release an active assignment and reopen the request for another provider."""
    clean_note = (note or "").strip()
    req = db.session.get(BreakdownRequest, request_id)
    if req is None:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)
    if req.status not in {"ACCEPTED", "ON_THE_WAY"} or req.assigned_provider_id is None:
        raise AppError(
            "REQUEST_NOT_SWITCHABLE",
            "Only an accepted or on-the-way assignment can be switched.",
            409,
        )

    provider = db.session.get(ProviderProfile, req.assigned_provider_id)
    is_owner = actor.id == req.customer_id
    is_provider = provider is not None and actor.id == provider.user_id
    is_admin = actor.role == "ADMIN"
    if not (is_owner or is_provider or is_admin):
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)
    if actor.role == "PROVIDER" and not is_provider:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)
    if actor.role == "CUSTOMER" and not is_owner:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)
    if len(clean_note) < 2 or len(clean_note) > 255:
        raise AppError(
            "VALIDATION_ERROR",
            "A reason between 2 and 255 characters is required.",
            422,
            {"note": ["Enter a reason between 2 and 255 characters."]},
        )

    attempt = (
        db.session.query(ProviderAttempt)
        .filter(
            ProviderAttempt.request_id == req.id,
            ProviderAttempt.provider_id == req.assigned_provider_id,
            ProviderAttempt.outcome == "ACCEPTED",
        )
        .first()
    )
    if attempt is None:
        raise AppError("REQUEST_ASSIGNMENT_INCONSISTENT", "Active provider assignment was not found.", 409)

    now = _utcnow()
    old_status = req.status
    provider_id = req.assigned_provider_id
    result = db.session.execute(
        update(BreakdownRequest)
        .where(
            BreakdownRequest.id == req.id,
            BreakdownRequest.status == old_status,
            BreakdownRequest.assigned_provider_id == provider_id,
        )
        .values(status="PENDING", assigned_provider_id=None, updated_at=now)
    )
    if result.rowcount != 1:
        db.session.rollback()
        raise AppError("CONCURRENT_MODIFICATION", "Request assignment changed concurrently.", 409)

    changed_attempt = db.session.execute(
        update(ProviderAttempt)
        .where(ProviderAttempt.id == attempt.id, ProviderAttempt.outcome == "ACCEPTED")
        .values(outcome="CANCELLED", responded_at=now, rejection_reason=clean_note, updated_at=now)
    )
    if changed_attempt.rowcount != 1:
        db.session.rollback()
        raise AppError("CONCURRENT_MODIFICATION", "Provider response changed concurrently.", 409)

    db.session.execute(
        update(Quotation)
        .where(
            Quotation.request_id == req.id,
            Quotation.provider_id == provider_id,
            Quotation.status.in_(["PROPOSED", "ACCEPTED"]),
        )
        .values(status="VOIDED", decided_at=now)
    )
    _release_provider_capacity(provider_id, now)
    db.session.add(
        RequestStatusHistory(
            request_id=req.id,
            old_status=old_status,
            new_status="PENDING",
            actor_user_id=actor.id,
            note=clean_note[:255],
            created_at=now,
        )
    )
    if is_admin:
        log_audit(
            actor_user_id=actor.id,
            action="ADMIN_REASSIGN_REQUEST",
            entity_type="BreakdownRequest",
            entity_id=req.id,
            metadata={"provider_id": provider_id, "reason": clean_note},
            commit=False,
        )

    customer_message = f"Your request {req.reference_number} is open for another provider."
    create_notification(
        user_id=req.customer_id,
        event_type="REQUEST_REOPENED",
        title="Provider assignment released",
        message=customer_message,
        entity_type="BreakdownRequest",
        entity_id=req.id,
        commit=False,
    )
    if provider is not None and actor.id != provider.user_id:
        create_notification(
            user_id=provider.user_id,
            event_type="ASSIGNMENT_CANCELLED",
            title="Job assignment cancelled",
            message=f"Your assignment for {req.reference_number} has been released.",
            entity_type="BreakdownRequest",
            entity_id=req.id,
            commit=False,
        )
    db.session.flush()
    db.session.expire_all()
    updated_req = db.session.get(BreakdownRequest, request_id)
    assert updated_req is not None
    body = updated_req.to_dict()
    db.session.commit()
    return 200, body
