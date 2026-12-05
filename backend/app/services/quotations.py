"""Versioned quotation submission and customer decision service."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, update

from app.errors import AppError
from app.extensions import db
from app.models.provider import ProviderProfile
from app.models.request import BreakdownRequest, Quotation
from app.models.user import User
from app.services.idempotency import check_idempotency, compute_request_hash, store_idempotency
from app.services.notifications import create_notification


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def submit_quotation(
    *,
    provider_user: User,
    request_id: int,
    amount: int,
    notes: str | None = None,
    idempotency_key: str | None = None,
) -> tuple[int, dict]:
    """Assigned provider submits or revises a quotation (creates a new versioned row)."""
    if amount < 0:
        raise AppError(
            "VALIDATION_ERROR",
            "Quotation amount cannot be negative.",
            422,
            {"amount": ["Amount must be >= 0 paise."]},
        )

    op = "submit_quotation"
    req_hash = compute_request_hash(
        {"request_id": request_id, "amount": amount, "notes": (notes or "").strip()}
    )
    cached = check_idempotency(
        user_id=provider_user.id, operation=op, key=idempotency_key, request_hash=req_hash
    )
    if cached is not None:
        return cached

    provider = (
        db.session.query(ProviderProfile)
        .filter(ProviderProfile.user_id == provider_user.id)
        .first()
    )
    if provider is None:
        raise AppError("NOT_FOUND", "Provider profile not found.", 404)

    req = db.session.get(BreakdownRequest, request_id)
    if req is None or req.assigned_provider_id != provider.id:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)

    if req.status not in {"ACCEPTED", "ON_THE_WAY"}:
        raise AppError(
            "QUOTATION_NOT_ALLOWED",
            "Quotations can only be submitted while request is ACCEPTED or ON_THE_WAY.",
            409,
        )

    accepted = (
        db.session.query(Quotation.id)
        .filter(Quotation.request_id == req.id, Quotation.status == "ACCEPTED")
        .first()
    )
    if accepted is not None:
        raise AppError(
            "QUOTATION_ALREADY_ACCEPTED",
            "A quotation has already been accepted for this request.",
            409,
        )

    max_ver = (
        db.session.query(func.coalesce(func.max(Quotation.version), 0))
        .filter(Quotation.request_id == req.id)
        .scalar()
        or 0
    )

    # Supersede any open PROPOSED quotation without overwriting it
    db.session.execute(
        update(Quotation)
        .where(Quotation.request_id == req.id, Quotation.status == "PROPOSED")
        .values(status="SUPERSEDED")
    )

    quotation = Quotation(
        request_id=req.id,
        provider_id=provider.id,
        version=int(max_ver) + 1,
        amount=amount,
        currency="INR",
        notes=(notes or "").strip() or None,
        status="PROPOSED",
        created_at=_utcnow(),
    )
    db.session.add(quotation)
    db.session.flush()

    body = quotation.to_dict()
    create_notification(
        user_id=req.customer_id,
        event_type="QUOTATION_RECEIVED",
        title="Quotation Received",
        message=f"A new quotation (v{quotation.version}) was submitted for {req.reference_number}.",
        entity_type="BreakdownRequest",
        entity_id=req.id,
        commit=False,
    )
    store_idempotency(
        user_id=provider_user.id,
        operation=op,
        key=idempotency_key,
        request_hash=req_hash,
        response_status=201,
        response_body=body,
    )
    db.session.commit()
    return 201, body


def decide_quotation(
    *,
    customer: User,
    request_id: int,
    decision: str,
    idempotency_key: str | None = None,
) -> tuple[int, dict]:
    """Owning customer accepts or declines the latest PROPOSED quotation."""
    clean_decision = (decision or "").strip().upper()
    if clean_decision not in {"ACCEPT", "DECLINE"}:
        raise AppError(
            "VALIDATION_ERROR",
            "Decision must be ACCEPT or DECLINE.",
            422,
            {"decision": ["Must be ACCEPT or DECLINE."]},
        )

    op = "decide_quotation"
    req_hash = compute_request_hash({"request_id": request_id, "decision": clean_decision})
    cached = check_idempotency(
        user_id=customer.id, operation=op, key=idempotency_key, request_hash=req_hash
    )
    if cached is not None:
        return cached

    req = db.session.get(BreakdownRequest, request_id)
    if req is None or req.customer_id != customer.id:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)

    accepted = (
        db.session.query(Quotation.id)
        .filter(Quotation.request_id == req.id, Quotation.status == "ACCEPTED")
        .first()
    )
    if accepted is not None:
        raise AppError(
            "QUOTATION_ALREADY_ACCEPTED",
            "A quotation has already been accepted for this request.",
            409,
        )

    latest = (
        db.session.query(Quotation)
        .filter(Quotation.request_id == req.id, Quotation.status == "PROPOSED")
        .order_by(Quotation.version.desc())
        .first()
    )
    if latest is None:
        raise AppError("NOT_FOUND", "No pending quotation found for this request.", 404)

    latest.status = "ACCEPTED" if clean_decision == "ACCEPT" else "DECLINED"
    latest.decided_at = _utcnow()
    db.session.flush()

    body = latest.to_dict()
    prov = db.session.get(ProviderProfile, latest.provider_id)
    if prov is not None:
        create_notification(
            user_id=prov.user_id,
            event_type=f"QUOTATION_{latest.status}",
            title=f"Quotation {latest.status.title()}",
            message=f"Customer {latest.status.lower()} quotation v{latest.version} for {req.reference_number}.",
            entity_type="BreakdownRequest",
            entity_id=req.id,
            commit=False,
        )
    store_idempotency(
        user_id=customer.id,
        operation=op,
        key=idempotency_key,
        request_hash=req_hash,
        response_status=200,
        response_body=body,
    )
    db.session.commit()
    return 200, body
