"""Controlled Demo Provider Mode provisioning and deterministic location-based matching."""

from __future__ import annotations

import hashlib
import os
import random

from flask import current_app

from app.extensions import db
from app.models.provider import ProviderProfile, ProviderService, ServiceCategory
from app.models.request import BreakdownRequest, ProviderAttempt
from app.models.user import User
from app.services.passwords import hash_password

DEMO_DISCLAIMER = (
    "DEMO MODE — These mechanic shops, addresses, ratings and reviews are fictional sample data "
    "for demonstration. They are not verified real businesses."
)

_DEMO_SHOP_TEMPLATES = (
    {
        "slug": "1",
        "name_pattern": "{area} Auto Care",
        "phone": "9000900101",
        "rating": 4.8,
        "reviews": 126,
        "min_paise": 30000,
        "max_paise": 65000,
        "experience": "8+ yrs experience (Demo)",
        "bio": "Multi-brand roadside mechanical & quick-repair assistance.",
        "street": "12th Main Road",
    },
    {
        "slug": "2",
        "name_pattern": "Metro Bike & Car Rescue",
        "phone": "9000900102",
        "rating": 4.6,
        "reviews": 89,
        "min_paise": 25000,
        "max_paise": 55000,
        "experience": "6+ yrs experience (Demo)",
        "bio": "Fast two-wheeler and four-wheeler roadside dispatch.",
        "street": "Station Road",
    },
    {
        "slug": "3",
        "name_pattern": "QuickFix Motors",
        "phone": "9000900103",
        "rating": 4.4,
        "reviews": 67,
        "min_paise": 35000,
        "max_paise": 75000,
        "experience": "5+ yrs experience (Demo)",
        "bio": "On-spot diagnostics, electricals, and tyre support.",
        "street": "100 Feet Cross Road",
    },
    {
        "slug": "4",
        "name_pattern": "Roadside Experts",
        "phone": "9000900104",
        "rating": 4.7,
        "reviews": 104,
        "min_paise": 40000,
        "max_paise": 80000,
        "experience": "9+ yrs experience (Demo)",
        "bio": "24x7 breakdown recovery and towing coordination.",
        "street": "Bypass Ring Junction",
    },
    {
        "slug": "5",
        "name_pattern": "CityRide Mechanics",
        "phone": "9000900105",
        "rating": 4.3,
        "reviews": 52,
        "min_paise": 20000,
        "max_paise": 50000,
        "experience": "4+ yrs experience (Demo)",
        "bio": "Budget-friendly puncture, battery, and fuel assistance.",
        "street": "Market Circle",
    },
    {
        "slug": "6",
        "name_pattern": "SpeedAssist Garage",
        "phone": "9000900106",
        "rating": 4.5,
        "reviews": 93,
        "min_paise": 30000,
        "max_paise": 70000,
        "experience": "7+ yrs experience (Demo)",
        "bio": "Reliable breakdown repair and workshop towing.",
        "street": "Extension Main",
    },
)

_SAMPLE_REVIEW_POOL = (
    "Sample demo review: Quick response and helpful service.",
    "Sample demo review: Reasonable pricing and professional behaviour.",
    "Sample demo review: Good experience with the repair service.",
    "Sample demo review: Clear estimate explained before starting work.",
)


def is_demo_provider_mode_enabled() -> bool:
    """Return True only when DEMO_PROVIDER_MODE is explicitly enabled in config."""
    return bool(current_app.config.get("DEMO_PROVIDER_MODE", False))


def get_demo_provider_password() -> str:
    """Return configured demo provider password for local/demo provisioning."""
    return os.environ.get("DEMO_PROVIDER_PASSWORD", "DemoProvider!123")


def ensure_demo_providers() -> list[ProviderProfile]:
    """Idempotently provision 6 database-backed demo provider accounts and services."""
    categories = db.session.query(ServiceCategory).filter(ServiceCategory.is_active.is_(True)).all()
    demo_pw_hash = hash_password(get_demo_provider_password())
    profiles: list[ProviderProfile] = []

    for tpl in _DEMO_SHOP_TEMPLATES:
        email = f"demo-provider-{tpl['slug']}@roadresq.demo"
        user = db.session.query(User).filter(User.email == email).first()
        if user is None:
            user = User(
                name=f"Demo Mechanic {tpl['slug']}",
                email=email,
                phone=tpl["phone"],
                password_hash=demo_pw_hash,
                role="PROVIDER",
            )
            db.session.add(user)
            db.session.flush()

        profile = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()
        if profile is None:
            profile = ProviderProfile(
                user_id=user.id,
                business_name=tpl["name_pattern"].format(area="RoadResQ"),
                address=f"{tpl['street']} (Demo Location)",
                verification_status="APPROVED",
                availability_status="AVAILABLE",
                max_active_jobs=10,
                is_demo=True,
            )
            db.session.add(profile)
            db.session.flush()
        elif not profile.is_demo:
            profile.is_demo = True

        for cat in categories:
            svc = (
                db.session.query(ProviderService)
                .filter(
                    ProviderService.provider_id == profile.id,
                    ProviderService.category_id == cat.id,
                )
                .first()
            )
            if svc is None:
                db.session.add(
                    ProviderService(
                        provider_id=profile.id,
                        category_id=cat.id,
                        indicative_min_price=tpl["min_paise"],
                        indicative_max_price=tpl["max_paise"],
                        is_active=True,
                    )
                )
        profiles.append(profile)

    db.session.commit()
    return profiles


def _stable_rng(pin_code: str, locality: str, category_id: int) -> random.Random:
    norm_loc = " ".join((locality or "").strip().lower().split())
    seed_bytes = hashlib.sha256(f"{pin_code.strip()}|{norm_loc}|{category_id}".encode("utf-8")).digest()
    return random.Random(seed_bytes)


def generate_demo_provider_matches(
    *,
    category_id: int,
    pin_code: str,
    locality: str = "",
    landmark: str = "",
    excluded_provider_ids: set[int] | None = None,
) -> list[dict]:
    """Return 6 deterministic, location-aware demo provider matches backed by real DB IDs."""
    excluded = excluded_provider_ids or set()
    profiles = ensure_demo_providers()
    cat = db.session.get(ServiceCategory, category_id)
    cat_name = cat.name if cat else "Roadside Assistance"

    clean_loc = (locality or "").strip() or f"Area {pin_code}"
    clean_landmark = (landmark or "").strip()
    rng = _stable_rng(pin_code, clean_loc, category_id)

    # Deterministically shuffle template order per (PIN, locality, category) while keeping shop-to-profile stable
    indices = list(range(len(profiles)))
    rng.shuffle(indices)

    candidates: list[dict] = []
    for pos, idx in enumerate(indices):
        prov = profiles[idx]
        if prov.id in excluded:
            continue
        if (
            prov.verification_status != "APPROVED"
            or prov.availability_status != "AVAILABLE"
            or prov.active_job_count >= prov.max_active_jobs
        ):
            continue

        tpl = _DEMO_SHOP_TEMPLATES[idx]
        # Deterministic slight price & review variation by location/category
        price_delta = rng.choice((-5000, 0, 5000, 10000))
        min_p = max(15000, tpl["min_paise"] + price_delta)
        max_p = max(min_p + 20000, tpl["max_paise"] + price_delta)
        rating = round(min(4.9, max(4.1, tpl["rating"] + rng.choice((-0.1, 0.0, 0.1)))), 1)
        reviews = max(25, tpl["reviews"] + rng.randint(-8, 12))

        shop_name = tpl["name_pattern"].format(area=clean_loc.split(",")[0].strip()[:32] or "Local")
        if pos == 2 and clean_landmark:
            address = f"Near {clean_landmark}, {clean_loc}, {pin_code} (Illustrative Demo Address)"
        else:
            address = f"{tpl['street']}, {clean_loc}, {pin_code} (Illustrative Demo Address)"

        sample_reviews = [
            _SAMPLE_REVIEW_POOL[(idx + pos) % len(_SAMPLE_REVIEW_POOL)],
            _SAMPLE_REVIEW_POOL[(idx + pos + 1) % len(_SAMPLE_REVIEW_POOL)],
        ]

        candidates.append(
            {
                "provider_id": prov.id,
                "business_name": shop_name,
                "address": address,
                "locality": clean_loc,
                "pin_code": pin_code,
                "category_name": cat_name,
                "indicative_min_price": min_p,
                "indicative_max_price": max_p,
                "is_estimate": True,
                "is_demo": True,
                "rating_avg": rating,
                "rating_count": reviews,
                "description": tpl["bio"],
                "experience_label": tpl["experience"],
                "availability_label": "Available (Demo)",
                "sample_reviews": sample_reviews,
                "why_matches": (
                    f"Demo provider for {cat_name} in {clean_loc} ({pin_code}). "
                    "Estimated price — final amount confirmed through quotation."
                ),
            }
        )

    candidates.sort(key=lambda item: (item["indicative_min_price"], -item["rating_avg"], item["provider_id"]))
    return candidates


def reset_demo_data() -> dict[str, int]:
    """Safely remove demo requests, attempts, and demo provider accounts without touching real data."""
    from app.models.audit import AuditLog
    from app.models.complaint import Complaint
    from app.models.notification import Notification
    from app.models.provider import ProviderArea, ProviderDocument
    from app.models.request import Quotation, RequestStatusHistory, Review
    from app.models.user import PasswordResetToken, RefreshSession

    demo_req_ids = [
        row[0] for row in db.session.query(BreakdownRequest.id).filter(BreakdownRequest.is_demo.is_(True)).all()
    ]
    deleted_reqs = 0
    if demo_req_ids:
        db.session.query(Complaint).filter(Complaint.request_id.in_(demo_req_ids)).delete(synchronize_session=False)
        db.session.query(Review).filter(Review.request_id.in_(demo_req_ids)).delete(synchronize_session=False)
        db.session.query(Quotation).filter(Quotation.request_id.in_(demo_req_ids)).delete(synchronize_session=False)
        db.session.query(RequestStatusHistory).filter(RequestStatusHistory.request_id.in_(demo_req_ids)).delete(
            synchronize_session=False
        )
        db.session.query(ProviderAttempt).filter(ProviderAttempt.request_id.in_(demo_req_ids)).delete(
            synchronize_session=False
        )
        db.session.query(Notification).filter(
            Notification.entity_type == "BreakdownRequest",
            Notification.entity_id.in_(demo_req_ids),
        ).delete(synchronize_session=False)
        deleted_reqs = (
            db.session.query(BreakdownRequest)
            .filter(BreakdownRequest.id.in_(demo_req_ids))
            .delete(synchronize_session=False)
        )

    demo_prov_ids = [
        row[0] for row in db.session.query(ProviderProfile.id).filter(ProviderProfile.is_demo.is_(True)).all()
    ]
    deleted_provs = 0
    if demo_prov_ids:
        demo_user_ids = [
            row[0]
            for row in db.session.query(ProviderProfile.user_id).filter(ProviderProfile.id.in_(demo_prov_ids)).all()
        ]
        db.session.query(ProviderAttempt).filter(ProviderAttempt.provider_id.in_(demo_prov_ids)).delete(
            synchronize_session=False
        )
        db.session.query(ProviderService).filter(ProviderService.provider_id.in_(demo_prov_ids)).delete(
            synchronize_session=False
        )
        db.session.query(ProviderArea).filter(ProviderArea.provider_id.in_(demo_prov_ids)).delete(
            synchronize_session=False
        )
        db.session.query(ProviderDocument).filter(ProviderDocument.provider_id.in_(demo_prov_ids)).delete(
            synchronize_session=False
        )
        deleted_provs = (
            db.session.query(ProviderProfile)
            .filter(ProviderProfile.id.in_(demo_prov_ids))
            .delete(synchronize_session=False)
        )
        if demo_user_ids:
            db.session.query(Notification).filter(Notification.user_id.in_(demo_user_ids)).delete(
                synchronize_session=False
            )
            db.session.query(RefreshSession).filter(RefreshSession.user_id.in_(demo_user_ids)).delete(
                synchronize_session=False
            )
            db.session.query(PasswordResetToken).filter(PasswordResetToken.user_id.in_(demo_user_ids)).delete(
                synchronize_session=False
            )
            db.session.query(AuditLog).filter(AuditLog.actor_user_id.in_(demo_user_ids)).delete(
                synchronize_session=False
            )
            db.session.query(User).filter(User.id.in_(demo_user_ids)).delete(synchronize_session=False)

    db.session.commit()
    return {"deleted_demo_requests": deleted_reqs, "deleted_demo_providers": deleted_provs}
