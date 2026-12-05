"""Customer review submission and provider rating summary service."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.errors import AppError
from app.extensions import db
from app.models.provider import ProviderProfile
from app.models.request import BreakdownRequest, Review
from app.models.user import User
from app.services.idempotency import check_idempotency, compute_request_hash, store_idempotency
from app.services.notifications import create_notification


def submit_review(
    *,
    customer: User,
    request_id: int,
    rating: int,
    comment: str | None = None,
    idempotency_key: str | None = None,
) -> tuple[int, dict]:
    """Submit a single 1-5 review for a COMPLETED request."""
    if not isinstance(rating, int) or rating < 1 or rating > 5:
        raise AppError(
            "VALIDATION_ERROR",
            "Rating must be an integer between 1 and 5.",
            422,
            {"rating": ["Rating must be between 1 and 5."]},
        )

    op = "submit_review"
    req_hash = compute_request_hash(
        {"request_id": request_id, "rating": rating, "comment": (comment or "").strip()}
    )
    cached = check_idempotency(
        user_id=customer.id, operation=op, key=idempotency_key, request_hash=req_hash
    )
    if cached is not None:
        return cached

    req = db.session.get(BreakdownRequest, request_id)
    if req is None or req.customer_id != customer.id:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)

    if req.status != "COMPLETED":
        raise AppError(
            "REQUEST_NOT_COMPLETED",
            "You can only review a request after it is COMPLETED.",
            409,
        )

    if req.assigned_provider_id is None:
        raise AppError("NO_ASSIGNED_PROVIDER", "No provider assigned to this request.", 409)

    existing = db.session.query(Review.id).filter(Review.request_id == req.id).first()
    if existing is not None:
        raise AppError(
            "REVIEW_ALREADY_EXISTS",
            "A review has already been submitted for this request.",
            409,
        )

    review = Review(
        request_id=req.id,
        customer_id=customer.id,
        provider_id=req.assigned_provider_id,
        rating=rating,
        comment=(comment or "").strip() or None,
    )
    db.session.add(review)
    try:
        db.session.flush()
    except IntegrityError as exc:
        db.session.rollback()
        raise AppError(
            "REVIEW_ALREADY_EXISTS",
            "A review has already been submitted for this request.",
            409,
        ) from exc

    # Recompute provider rating_avg and rating_count from stored reviews
    avg_val, cnt_val = (
        db.session.query(func.avg(Review.rating), func.count(Review.id))
        .filter(Review.provider_id == req.assigned_provider_id)
        .first()
        or (None, 0)
    )
    provider = db.session.get(ProviderProfile, req.assigned_provider_id)
    if provider is not None:
        provider.rating_avg = round(float(avg_val), 2) if avg_val is not None else None
        provider.rating_count = int(cnt_val or 0)
        create_notification(
            user_id=provider.user_id,
            event_type="REVIEW_RECEIVED",
            title="New Customer Review",
            message=f"You received a {rating}/5 rating for {req.reference_number}.",
            entity_type="BreakdownRequest",
            entity_id=req.id,
            commit=False,
        )

    body = review.to_dict()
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
