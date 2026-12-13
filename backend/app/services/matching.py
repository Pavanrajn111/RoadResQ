"""Deterministic rule-based provider matching service (no AI/ML)."""

from __future__ import annotations

from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService
from app.models.request import BreakdownRequest, ProviderAttempt

MIN_REVIEWS_FOR_SORT = 3


def find_matching_providers_for_criteria(
    *,
    category_id: int,
    pin_code: str,
    excluded_provider_ids: set[int] | None = None,
) -> list[dict]:
    """Return eligible, approved, available providers for a category and PIN code."""
    excluded = excluded_provider_ids or set()

    rows = (
        db.session.query(ProviderProfile, ProviderService, ProviderArea)
        .join(ProviderService, ProviderService.provider_id == ProviderProfile.id)
        .join(ProviderArea, ProviderArea.provider_id == ProviderProfile.id)
        .filter(
            ProviderProfile.verification_status == "APPROVED",
            ProviderProfile.availability_status == "AVAILABLE",
            ProviderProfile.active_job_count < ProviderProfile.max_active_jobs,
            ProviderService.category_id == category_id,
            ProviderService.is_active.is_(True),
            ProviderArea.pin_code == pin_code,
            ProviderArea.is_active.is_(True),
        )
        .all()
    )

    candidates: list[dict] = []
    for prov, svc, area in rows:
        if prov.id in excluded:
            continue
        rating_for_display = prov.rating_avg if prov.rating_count >= MIN_REVIEWS_FOR_SORT else None
        sort_rating = -(prov.rating_avg or 0.0) if prov.rating_count >= MIN_REVIEWS_FOR_SORT else 0.0
        candidates.append(
            {
                "provider_id": prov.id,
                "business_name": prov.business_name,
                "locality": area.locality,
                "pin_code": area.pin_code,
                "indicative_min_price": svc.indicative_min_price,
                "indicative_max_price": svc.indicative_max_price,
                "is_estimate": True,
                "rating_avg": rating_for_display,
                "rating_count": prov.rating_count,
                "why_matches": (
                    f"Admin-verified, currently Available, covers PIN {area.pin_code} ({area.locality}), "
                    f"and offers {svc.category.name if svc.category else 'this service'}."
                ),
                "_sort_key": (svc.indicative_min_price, sort_rating, prov.id),
            }
        )

    candidates.sort(key=lambda item: item["_sort_key"])
    for item in candidates:
        item.pop("_sort_key", None)
    return candidates


def find_matching_providers(req: BreakdownRequest) -> list[dict]:
    """Return eligible, approved, available providers sorted by price then rating."""
    excluded_provider_ids = {
        row[0]
        for row in db.session.query(ProviderAttempt.provider_id)
        .filter(ProviderAttempt.request_id == req.id)
        .all()
    }
    return find_matching_providers_for_criteria(
        category_id=req.category_id,
        pin_code=req.pin_code,
        excluded_provider_ids=excluded_provider_ids,
    )
