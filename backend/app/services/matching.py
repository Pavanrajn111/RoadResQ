"""Deterministic rule-based provider matching service with controlled Demo Provider Mode."""

from __future__ import annotations

from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService
from app.models.request import BreakdownRequest, ProviderAttempt
from app.services.demo_providers import (
    generate_demo_provider_matches,
    is_demo_provider_mode_enabled,
)

MIN_REVIEWS_FOR_SORT = 3


def find_matching_providers_for_criteria(
    *,
    category_id: int,
    pin_code: str,
    excluded_provider_ids: set[int] | None = None,
) -> list[dict]:
    """Priority 1: Return eligible, approved, available REAL providers for a category and PIN code."""
    excluded = excluded_provider_ids or set()

    rows = (
        db.session.query(ProviderProfile, ProviderService, ProviderArea)
        .join(ProviderService, ProviderService.provider_id == ProviderProfile.id)
        .join(ProviderArea, ProviderArea.provider_id == ProviderProfile.id)
        .filter(
            ProviderProfile.is_demo.is_(False),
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
        cat_name = svc.category.name if svc.category else "this service"
        candidates.append(
            {
                "provider_id": prov.id,
                "business_name": prov.business_name,
                "address": prov.address,
                "locality": area.locality,
                "pin_code": area.pin_code,
                "category_name": cat_name,
                "indicative_min_price": svc.indicative_min_price,
                "indicative_max_price": svc.indicative_max_price,
                "is_estimate": True,
                "is_demo": False,
                "rating_avg": rating_for_display,
                "rating_count": prov.rating_count,
                "description": "",
                "experience_label": "",
                "availability_label": "Available",
                "sample_reviews": [],
                "why_matches": (
                    f"Admin-verified, currently Available, covers PIN {area.pin_code} ({area.locality}), "
                    f"and offers {cat_name}."
                ),
                "_sort_key": (svc.indicative_min_price, sort_rating, prov.id),
            }
        )

    candidates.sort(key=lambda item: item["_sort_key"])
    for item in candidates:
        item.pop("_sort_key", None)
    return candidates


def find_hybrid_providers(
    *,
    category_id: int,
    pin_code: str,
    locality: str = "",
    landmark: str = "",
    excluded_provider_ids: set[int] | None = None,
) -> tuple[list[dict], bool]:
    """Return (matches, used_demo_mode) respecting Priority 1 (Real) -> Priority 2 (Demo) -> Priority 3 (Empty)."""
    real_matches = find_matching_providers_for_criteria(
        category_id=category_id,
        pin_code=pin_code,
        excluded_provider_ids=excluded_provider_ids,
    )
    if real_matches:
        return real_matches, False

    if is_demo_provider_mode_enabled():
        demo_matches = generate_demo_provider_matches(
            category_id=category_id,
            pin_code=pin_code,
            locality=locality,
            landmark=landmark,
            excluded_provider_ids=excluded_provider_ids,
        )
        return demo_matches, True

    return [], False


def find_matching_providers(req: BreakdownRequest) -> list[dict]:
    """Return eligible, approved, available real providers sorted by price then rating."""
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


def find_matching_providers_for_request(req: BreakdownRequest) -> tuple[list[dict], bool]:
    """Return (matches, used_demo_mode) for an existing BreakdownRequest."""
    excluded_provider_ids = {
        row[0]
        for row in db.session.query(ProviderAttempt.provider_id)
        .filter(ProviderAttempt.request_id == req.id)
        .all()
    }
    return find_hybrid_providers(
        category_id=req.category_id,
        pin_code=req.pin_code,
        locality=req.locality,
        landmark=req.landmark,
        excluded_provider_ids=excluded_provider_ids,
    )
