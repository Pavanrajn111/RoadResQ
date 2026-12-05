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
    ("ACCEPTED", "CANCELLED"): {"PROVIDER", "ADMIN"},
    ("ON_THE_WAY", "WORK_STARTED"): {"PROVIDER"},
    ("WORK_STARTED", "COMPLETED"): {"PROVIDER"},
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
            "Requests cannot be cancelled once work has started.",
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

    if (old_status, new_status) == ("ACCEPTED", "CANCELLED") and not current_app.config.get(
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

    # Cancel any open OFFERED attempt if request was cancelled while PENDING
    if old_status == "PENDING" and new_status == "CANCELLED":
        db.session.execute(
            update(ProviderAttempt)
            .where(ProviderAttempt.request_id == req.id, ProviderAttempt.outcome == "OFFERED")
            .values(outcome="CANCELLED", responded_at=now, updated_at=now)
        )

    # Release provider capacity on COMPLETED or ACCEPTED -> CANCELLED
    if req.assigned_provider_id is not None and (
        new_status == "COMPLETED" or (old_status == "ACCEPTED" and new_status == "CANCELLED")
    ):
        _release_provider_capacity(req.assigned_provider_id, now)

    db.session.add(
        RequestStatusHistory(
            request_id=req.id,
            old_status=old_status,
            new_status=new_status,
            actor_user_id=actor.id,
            note=(note or "").strip()[:255] or None,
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
