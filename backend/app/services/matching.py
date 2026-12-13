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


def get_demo_indian_shops(
    *,
    category_name: str,
    pin_code: str,
    locality: str = "",
) -> list[dict]:
    """Return consistent Indian mechanic/repair shop listings for demo when a PIN has no DB providers."""
    area_label = locality.strip() or f"PIN {pin_code}"
    cat_lower = (category_name or "").lower()

    if any(k in cat_lower for k in ("tyre", "tire", "puncture")):
        shop_names = [
            "Sri Balaji Tyre & Puncture Works",
            "Apex Tubeless & Wheel Care",
            "Namma Highway Tyre Point",
            "Metro Quick Puncture Hub",
            "Shree Ganesh Tyre & Alignment",
        ]
    elif any(k in cat_lower for k in ("battery", "jump", "electric")):
        shop_names = [
            "Shakti Auto Electricals & Battery",
            "Amaron Roadside Jumpstart Point",
            "VoltCare Express Auto Works",
            "Metro Battery & Starter Hub",
            "Sri Sai Auto Electrical Care",
        ]
    elif "tow" in cat_lower:
        shop_names = [
            "Garuda 24x7 Crane & Towing",
            "SafeHaul Roadside Recovery",
            "Bharat Highway Towing Service",
            "QuickLift Flatbed Recovery",
            "Namma Rescue Towing Co.",
        ]
    elif "fuel" in cat_lower:
        shop_names = [
            "Express Roadside Fuel Assist",
            "Highway Fuel & Jerrycan Delivery",
            "Metro 24x7 Fuel Drop",
            "Namma Petrol & Diesel Assist",
            "RapidRefuel Roadside Hub",
        ]
    else:
        shop_names = [
            "Sri Lakshmi Auto Works",
            "Bharath Multi-Brand Garage",
            "Raja & Sons Roadside Mechanics",
            "Highway 24x7 Mechanic Hub",
            "Shree Sai Motors & Repair",
        ]

    # Varied prices (paise), ratings, and review counts so all filters/sorts work visibly
    presets = [
        (25000, 45000, 4.8, 64, area_label),
        (40000, 75000, 4.5, 31, area_label),
        (65000, 110000, 4.1, 18, f"Near {area_label}"),
        (95000, 160000, 3.8, 9, area_label),
        (150000, 240000, 3.2, 4, f"{area_label} Main Road"),
    ]

    shops: list[dict] = []
    for idx, (name, (pmin, pmax, rating, reviews, loc_text)) in enumerate(zip(shop_names, presets), start=1):
        shops.append(
            {
                "provider_id": -idx,
                "business_name": name,
                "locality": loc_text,
                "pin_code": pin_code,
                "indicative_min_price": pmin,
                "indicative_max_price": pmax,
                "is_estimate": True,
                "is_demo_preview": True,
                "rating_avg": rating,
                "rating_count": reviews,
                "why_matches": (
                    f"Covers {loc_text} ({pin_code}) for {category_name or 'roadside assistance'}."
                ),
            }
        )
    return shops
