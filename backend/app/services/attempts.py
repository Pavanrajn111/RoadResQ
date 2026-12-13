"""ProviderAttempt lifecycle, lazy timeout expiry, and atomic concurrent acceptance."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import text, update
from sqlalchemy.exc import IntegrityError, OperationalError

from app.errors import AppError
from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService
from app.models.request import BreakdownRequest, ProviderAttempt, RequestStatusHistory
from app.models.user import User
from app.services.audit import log_audit
from app.services.demo_providers import is_demo_provider_mode_enabled
from app.services.idempotency import check_idempotency, compute_request_hash, store_idempotency
from app.services.notifications import create_notification


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def expire_overdue_attempts(
    *, request_id: int | None = None, provider_id: int | None = None
) -> int:
    """Lazily and idempotently mark overdue OFFERED attempts as NO_RESPONSE."""
    now = _utcnow()
    stmt = (
        update(ProviderAttempt)
        .where(
            ProviderAttempt.outcome == "OFFERED",
            ProviderAttempt.expires_at <= now,
        )
        .values(outcome="NO_RESPONSE", responded_at=now, updated_at=now)
    )
    if request_id is not None:
        stmt = stmt.where(ProviderAttempt.request_id == request_id)
    if provider_id is not None:
        stmt = stmt.where(ProviderAttempt.provider_id == provider_id)

    result = db.session.execute(stmt)
    if result.rowcount:
        db.session.commit()
    else:
        db.session.rollback()
    return result.rowcount or 0


def _is_provider_eligible_for_request(provider: ProviderProfile, req: BreakdownRequest) -> bool:
    if provider.is_demo and not is_demo_provider_mode_enabled():
        return False
    if provider.verification_status != "APPROVED":
        return False
    if provider.availability_status != "AVAILABLE":
        return False
    if provider.active_job_count >= provider.max_active_jobs:
        return False
    has_service = (
        db.session.query(ProviderService.id)
        .filter(
            ProviderService.provider_id == provider.id,
            ProviderService.category_id == req.category_id,
            ProviderService.is_active.is_(True),
        )
        .first()
        is not None
    )
    if not has_service:
        return False
    if provider.is_demo:
        # Demo providers cover any requested PIN dynamically when DEMO_PROVIDER_MODE is enabled.
        return True
    has_area = (
        db.session.query(ProviderArea.id)
        .filter(
            ProviderArea.provider_id == provider.id,
            ProviderArea.pin_code == req.pin_code,
            ProviderArea.is_active.is_(True),
        )
        .first()
        is not None
    )
    return has_area


def select_provider_for_request(
    *,
    customer: User,
    request_id: int,
    provider_id: int,
    idempotency_key: str | None = None,
) -> tuple[int, dict]:
    """Customer selects an eligible provider for a PENDING request (does not reserve capacity)."""
    expire_overdue_attempts(request_id=request_id)

    op = "select_provider"
    req_hash = compute_request_hash({"request_id": request_id, "provider_id": provider_id})
    cached = check_idempotency(
        user_id=customer.id,
        operation=op,
        key=idempotency_key,
        request_hash=req_hash,
    )
    if cached is not None:
        return cached

    req = db.session.get(BreakdownRequest, request_id)
    if req is None or (req.customer_id != customer.id and customer.role != "ADMIN"):
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)

    if req.status != "PENDING":
        raise AppError(
            "REQUEST_NOT_PENDING",
            "A provider can only be selected while the request is PENDING.",
            409,
        )

    active_offer = (
        db.session.query(ProviderAttempt)
        .filter(ProviderAttempt.request_id == req.id, ProviderAttempt.outcome == "OFFERED")
        .first()
    )
    if active_offer is not None:
        raise AppError(
            "ATTEMPT_ALREADY_PENDING",
            "A provider offer is already awaiting response for this request.",
            409,
        )

    prior = (
        db.session.query(ProviderAttempt)
        .filter(
            ProviderAttempt.request_id == req.id,
            ProviderAttempt.provider_id == provider_id,
        )
        .first()
    )
    if prior is not None:
        raise AppError(
            "PROVIDER_ALREADY_ATTEMPTED",
            "This provider has already responded or timed out for this request.",
            409,
        )

    provider = db.session.get(ProviderProfile, provider_id)
    if provider is None or not _is_provider_eligible_for_request(provider, req):
        raise AppError(
            "PROVIDER_INELIGIBLE",
            "Selected provider is no longer eligible or available.",
            409,
        )

    now = _utcnow()
    if provider.is_demo:
        req.is_demo = True
    timeout_mins = int(current_app.config.get("PROVIDER_RESPONSE_TIMEOUT_MINUTES", 10))
    attempt = ProviderAttempt(
        request_id=req.id,
        provider_id=provider.id,
        outcome="OFFERED",
        offered_at=now,
        expires_at=now + timedelta(minutes=timeout_mins),
    )
    db.session.add(attempt)
    try:
        db.session.flush()
    except IntegrityError as exc:
        db.session.rollback()
        raise AppError(
            "PROVIDER_ALREADY_ATTEMPTED",
            "This provider has already been selected for this request.",
            409,
        ) from exc

    body = attempt.to_dict()
    create_notification(
        user_id=provider.user_id,
        event_type="PROVIDER_SELECTED",
        title="New Breakdown Offer",
        message=f"You have a new breakdown offer ({req.reference_number}) in PIN {req.pin_code}.",
        entity_type="BreakdownRequest",
        entity_id=req.id,
        commit=False,
    )
    store_idempotency(
        user_id=customer.id,
        operation=op,
        key=idempotency_key,
        request_hash=req_hash,
        response_status=201,
        response_body=body,
    )
    db.session.commit()
    return 201, body


def _begin_immediate_if_sqlite() -> None:
    """Acquire SQLite write lock upfront; no-op on PostgreSQL."""
    bind = db.session.get_bind()
    if bind is None or bind.dialect.name != "sqlite":
        return

    # Ensure no lingering read transaction before BEGIN IMMEDIATE
    db.session.rollback()
    for attempt in range(5):
        try:
            db.session.execute(text("BEGIN IMMEDIATE"))
            return
        except OperationalError as exc:
            if "locked" in str(exc).lower() or "busy" in str(exc).lower():
                db.session.rollback()
                time.sleep(0.02 * (attempt + 1))
                continue
            raise
    raise AppError("CONCURRENT_WRITE_BUSY", "System busy; please retry.", 409)


def accept_attempt(*, provider_user: User, request_id: int) -> BreakdownRequest:
    """Atomically accept a pending offered request with capacity and eligibility checks."""
    expire_overdue_attempts(request_id=request_id)

    provider = (
        db.session.query(ProviderProfile)
        .filter(ProviderProfile.user_id == provider_user.id)
        .first()
    )
    if provider is None:
        raise AppError("NOT_FOUND", "Provider profile not found.", 404)
    if provider.verification_status != "APPROVED":
        raise AppError("PROVIDER_NOT_APPROVED", "Provider is not approved.", 403)

    attempt = (
        db.session.query(ProviderAttempt)
        .filter(
            ProviderAttempt.request_id == request_id,
            ProviderAttempt.provider_id == provider.id,
        )
        .first()
    )
    if attempt is None:
        raise AppError("NOT_FOUND", "Offer not found for this provider.", 404)
    if attempt.outcome == "NO_RESPONSE":
        raise AppError("ATTEMPT_EXPIRED", "Response window has expired.", 409)
    if attempt.outcome != "OFFERED":
        raise AppError("ALREADY_HANDLED", "This offer has already been handled.", 409)

    req = db.session.get(BreakdownRequest, request_id)
    if req is None:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)

    if not _is_provider_eligible_for_request(provider, req):
        raise AppError(
            "PROVIDER_AT_CAPACITY",
            "You are at your job limit or no longer eligible for this request.",
            409,
        )

    attempt_id = attempt.id
    provider_id = provider.id
    now = _utcnow()

    _begin_immediate_if_sqlite()
    try:
        # 1. Conditional update request: PENDING -> ACCEPTED
        req_res = db.session.execute(
            update(BreakdownRequest)
            .where(
                BreakdownRequest.id == request_id,
                BreakdownRequest.status == "PENDING",
                BreakdownRequest.assigned_provider_id.is_(None),
            )
            .values(status="ACCEPTED", assigned_provider_id=provider_id, updated_at=now)
        )
        if req_res.rowcount != 1:
            db.session.rollback()
            raise AppError("ALREADY_HANDLED", "Request was already handled.", 409)

        # 2. Conditional update provider capacity: active_job_count + 1 WHERE count < max
        prov_res = db.session.execute(
            text(
                """
                UPDATE provider_profiles
                SET active_job_count = active_job_count + 1,
                    availability_status = CASE
                        WHEN active_job_count + 1 >= max_active_jobs THEN 'BUSY'
                        ELSE availability_status
                    END,
                    updated_at = :now
                WHERE id = :pid
                  AND verification_status = 'APPROVED'
                  AND availability_status = 'AVAILABLE'
                  AND active_job_count < max_active_jobs
                """
            ),
            {"pid": provider_id, "now": now},
        )
        if prov_res.rowcount != 1:
            db.session.rollback()
            raise AppError("PROVIDER_AT_CAPACITY", "You are at your job limit or unavailable.", 409)

        # 3. Conditional update attempt: OFFERED -> ACCEPTED
        att_res = db.session.execute(
            update(ProviderAttempt)
            .where(
                ProviderAttempt.id == attempt_id,
                ProviderAttempt.outcome == "OFFERED",
            )
            .values(outcome="ACCEPTED", responded_at=now, updated_at=now)
        )
        if att_res.rowcount != 1:
            db.session.rollback()
            raise AppError("ALREADY_HANDLED", "Offer was already handled.", 409)

        # 4. Status history row in the SAME transaction
        db.session.add(
            RequestStatusHistory(
                request_id=request_id,
                old_status="PENDING",
                new_status="ACCEPTED",
                actor_user_id=provider_user.id,
                note="Accepted by provider",
                created_at=now,
            )
        )

        # 5. Audit row in the SAME transaction
        log_audit(
            actor_user_id=provider_user.id,
            action="REQUEST_ACCEPTED",
            entity_type="BreakdownRequest",
            entity_id=request_id,
            metadata={"provider_id": provider_id, "attempt_id": attempt_id},
            commit=False,
        )
        create_notification(
            user_id=req.customer_id,
            event_type="PROVIDER_ACCEPTED",
            title="Provider Accepted Request",
            message=f"{provider.business_name} accepted your request {req.reference_number}.",
            entity_type="BreakdownRequest",
            entity_id=request_id,
            commit=False,
        )

        db.session.commit()
    except AppError:
        raise
    except Exception:
        db.session.rollback()
        raise

    db.session.expire_all()
    accepted_req = db.session.get(BreakdownRequest, request_id)
    assert accepted_req is not None
    return accepted_req


def reject_attempt(*, provider_user: User, request_id: int, reason: str) -> ProviderAttempt:
    """Provider rejects an offered request; request remains PENDING for re-selection."""
    expire_overdue_attempts(request_id=request_id)

    clean_reason = (reason or "").strip()
    if len(clean_reason) < 2 or len(clean_reason) > 255:
        raise AppError(
            "VALIDATION_ERROR",
            "Rejection reason must be between 2 and 255 characters.",
            422,
            {"reason": ["Rejection reason is required (2 to 255 chars)."]},
        )

    provider = (
        db.session.query(ProviderProfile)
        .filter(ProviderProfile.user_id == provider_user.id)
        .first()
    )
    if provider is None:
        raise AppError("NOT_FOUND", "Provider profile not found.", 404)

    attempt = (
        db.session.query(ProviderAttempt)
        .filter(
            ProviderAttempt.request_id == request_id,
            ProviderAttempt.provider_id == provider.id,
        )
        .first()
    )
    if attempt is None:
        raise AppError("NOT_FOUND", "Offer not found for this provider.", 404)
    if attempt.outcome == "NO_RESPONSE":
        raise AppError("ATTEMPT_EXPIRED", "Response window has already expired.", 409)
    if attempt.outcome != "OFFERED":
        raise AppError("ALREADY_HANDLED", "This offer has already been handled.", 409)

    now = _utcnow()
    attempt.outcome = "REJECTED"
    attempt.rejection_reason = clean_reason
    attempt.responded_at = now
    req = db.session.get(BreakdownRequest, request_id)
    if req is not None:
        create_notification(
            user_id=req.customer_id,
            event_type="PROVIDER_REJECTED",
            title="Provider Declined Offer",
            message=f"Provider declined {req.reference_number}. You can select another eligible provider.",
            entity_type="BreakdownRequest",
            entity_id=req.id,
            commit=False,
        )
    db.session.commit()
    return attempt
