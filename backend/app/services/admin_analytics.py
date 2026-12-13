"""Small operational aggregates used by the admin analytics screen and API."""

from __future__ import annotations

from sqlalchemy import func

from app.extensions import db
from app.models.provider import ServiceCategory
from app.models.request import BreakdownRequest, ProviderAttempt


def get_request_analytics() -> dict:
    by_area = (
        db.session.query(
            BreakdownRequest.locality,
            BreakdownRequest.pin_code,
            func.count(BreakdownRequest.id),
        )
        .filter(BreakdownRequest.is_demo.is_(False))
        .group_by(BreakdownRequest.locality, BreakdownRequest.pin_code)
        .order_by(func.count(BreakdownRequest.id).desc())
        .limit(10)
        .all()
    )
    by_category = (
        db.session.query(ServiceCategory.name, func.count(BreakdownRequest.id))
        .join(BreakdownRequest, BreakdownRequest.category_id == ServiceCategory.id)
        .filter(BreakdownRequest.is_demo.is_(False))
        .group_by(ServiceCategory.id, ServiceCategory.name)
        .order_by(func.count(BreakdownRequest.id).desc())
        .all()
    )
    response_samples = (
        db.session.query(ProviderAttempt.offered_at, ProviderAttempt.responded_at)
        .join(BreakdownRequest, BreakdownRequest.id == ProviderAttempt.request_id)
        .filter(
            BreakdownRequest.is_demo.is_(False),
            ProviderAttempt.outcome == "ACCEPTED",
            ProviderAttempt.responded_at.is_not(None),
        )
        .all()
    )
    elapsed_seconds = []
    for offered_at, responded_at in response_samples:
        if offered_at is None or responded_at is None:
            continue
        if offered_at.tzinfo is None and responded_at.tzinfo is not None:
            offered_at = offered_at.replace(tzinfo=responded_at.tzinfo)
        elif responded_at.tzinfo is None and offered_at.tzinfo is not None:
            responded_at = responded_at.replace(tzinfo=offered_at.tzinfo)
        duration = (responded_at - offered_at).total_seconds()
        if duration >= 0:
            elapsed_seconds.append(duration)
    average_response_seconds = (
        round(sum(elapsed_seconds) / len(elapsed_seconds), 1) if elapsed_seconds else None
    )
    return {
        "by_area": [
            {"locality": area, "pin_code": pin, "request_count": count}
            for area, pin, count in by_area
        ],
        "by_category": [
            {"category": category, "request_count": count}
            for category, count in by_category
        ],
        "average_provider_response_seconds": average_response_seconds,
        "accepted_offer_sample_size": len(elapsed_seconds),
    }
