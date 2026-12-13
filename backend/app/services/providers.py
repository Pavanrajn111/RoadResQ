"""Provider profile, services, PIN areas, categories, and admin verification services."""

from __future__ import annotations

from typing import Any

from app.errors import AppError
from app.extensions import db
from app.models.audit import AuditLog
from app.models.provider import (
    ProviderArea,
    ProviderProfile,
    ProviderService,
    ServiceCategory,
)
from app.services.audit import log_audit
from app.services.notifications import create_notification


def paginate_query(query, page: int = 1, per_page: int = 20) -> tuple[list[Any], dict[str, int]]:
    """Return (items, pagination_meta) for any SQLAlchemy select or query."""
    page = max(1, page)
    per_page = min(max(1, per_page), 100)
    selectable = query.statement if hasattr(query, "statement") else query
    pagination = db.paginate(selectable, page=page, per_page=per_page, error_out=False)
    return list(pagination.items), {
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total or 0,
        "pages": pagination.pages or 1,
    }


def get_provider_by_user_id(user_id: int) -> ProviderProfile:
    provider = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user_id).first()
    if provider is None:
        raise AppError("NOT_FOUND", "Provider profile not found.", 404)
    return provider


def create_provider_profile(
    *, user_id: int, business_name: str, address: str
) -> ProviderProfile:
    existing = db.session.query(ProviderProfile.id).filter(ProviderProfile.user_id == user_id).first()
    if existing is not None:
        raise AppError("PROFILE_ALREADY_EXISTS", "Provider profile already submitted.", 409)

    profile = ProviderProfile(
        user_id=user_id,
        business_name=business_name,
        address=address,
        verification_status="PENDING_VERIFICATION",
        availability_status="OFFLINE",
    )
    db.session.add(profile)
    db.session.commit()
    return profile


def update_provider_profile(
    provider: ProviderProfile, *, business_name: str, address: str
) -> ProviderProfile:
    provider.business_name = business_name
    provider.address = address
    db.session.commit()
    return provider


def _require_approved_provider(provider: ProviderProfile) -> None:
    if provider.verification_status != "APPROVED":
        raise AppError(
            "PROVIDER_NOT_APPROVED",
            "Provider account must be approved by an administrator first.",
            403,
        )


def upsert_provider_service(
    provider: ProviderProfile,
    *,
    category_id: int,
    indicative_min_price: int,
    indicative_max_price: int,
) -> ProviderService:
    _require_approved_provider(provider)

    category = db.session.get(ServiceCategory, category_id)
    if category is None or not category.is_active:
        raise AppError("NOT_FOUND", "Active service category not found.", 404)

    existing = (
        db.session.query(ProviderService)
        .filter(
            ProviderService.provider_id == provider.id,
            ProviderService.category_id == category_id,
        )
        .first()
    )
    if existing is not None:
        existing.indicative_min_price = indicative_min_price
        existing.indicative_max_price = indicative_max_price
        existing.is_active = True
        db.session.commit()
        return existing

    service = ProviderService(
        provider_id=provider.id,
        category_id=category_id,
        indicative_min_price=indicative_min_price,
        indicative_max_price=indicative_max_price,
        is_active=True,
    )
    db.session.add(service)
    db.session.commit()
    return service


def deactivate_provider_service(provider: ProviderProfile, service_id: int) -> None:
    service = (
        db.session.query(ProviderService)
        .filter(ProviderService.id == service_id, ProviderService.provider_id == provider.id)
        .first()
    )
    if service is None:
        raise AppError("NOT_FOUND", "Provider service not found.", 404)
    service.is_active = False
    db.session.commit()


def upsert_provider_area(
    provider: ProviderProfile, *, pin_code: str, locality: str
) -> ProviderArea:
    _require_approved_provider(provider)

    existing = (
        db.session.query(ProviderArea)
        .filter(ProviderArea.provider_id == provider.id, ProviderArea.pin_code == pin_code)
        .first()
    )
    if existing is not None:
        existing.locality = locality
        existing.is_active = True
        db.session.commit()
        return existing

    area = ProviderArea(
        provider_id=provider.id,
        pin_code=pin_code,
        locality=locality,
        is_active=True,
    )
    db.session.add(area)
    db.session.commit()
    return area


def deactivate_provider_area(provider: ProviderProfile, area_id: int) -> None:
    area = (
        db.session.query(ProviderArea)
        .filter(ProviderArea.id == area_id, ProviderArea.provider_id == provider.id)
        .first()
    )
    if area is None:
        raise AppError("NOT_FOUND", "Provider area not found.", 404)
    area.is_active = False
    db.session.commit()


def decide_provider_verification(
    *,
    admin_user_id: int,
    provider_id: int,
    decision: str,
    note: str | None = None,
) -> ProviderProfile:
    """Admin approves, rejects, or suspends a provider and records an AuditLog."""
    provider = db.session.get(ProviderProfile, provider_id)
    if provider is None:
        raise AppError("NOT_FOUND", "Provider not found.", 404)

    decision_map = {
        "APPROVE": "APPROVED",
        "REJECT": "REJECTED",
        "SUSPEND": "SUSPENDED",
    }
    target = decision_map.get((decision or "").strip().upper())
    if target is None:
        raise AppError(
            "VALIDATION_ERROR",
            "Decision must be APPROVE, REJECT, or SUSPEND.",
            422,
            {"decision": ["Must be APPROVE, REJECT, or SUSPEND."]},
        )

    old_status = provider.verification_status
    provider.verification_status = target
    provider.verification_note = (note or "").strip() or None
    if target in {"REJECTED", "SUSPENDED"}:
        provider.availability_status = "OFFLINE"

    log_audit(
        actor_user_id=admin_user_id,
        action=f"PROVIDER_{decision.strip().upper()}",
        entity_type="ProviderProfile",
        entity_id=provider.id,
        metadata={"old_status": old_status, "new_status": target, "note": provider.verification_note},
        commit=False,
    )
    create_notification(
        user_id=provider.user_id,
        event_type="PROVIDER_VERIFICATION_DECIDED",
        title="Provider Verification Updated",
        message=f"Your provider account status is now {target}.",
        entity_type="ProviderProfile",
        entity_id=provider.id,
        commit=False,
    )
    db.session.commit()
    return provider


def create_category(
    *,
    admin_user_id: int,
    name: str,
    description: str,
    requires_quotation: bool,
) -> ServiceCategory:
    existing = db.session.query(ServiceCategory.id).filter(ServiceCategory.name == name).first()
    if existing is not None:
        raise AppError("CATEGORY_EXISTS", "A category with this name already exists.", 409)

    cat = ServiceCategory(
        name=name,
        description=description,
        requires_quotation=requires_quotation,
        is_active=True,
    )
    db.session.add(cat)
    db.session.flush()
    log_audit(
        actor_user_id=admin_user_id,
        action="CATEGORY_CREATED",
        entity_type="ServiceCategory",
        entity_id=cat.id,
        metadata={"name": cat.name, "requires_quotation": cat.requires_quotation},
        commit=False,
    )
    db.session.commit()
    return cat


def update_category(
    *,
    admin_user_id: int,
    category_id: int,
    description: str | None = None,
    requires_quotation: bool | None = None,
    is_active: bool | None = None,
) -> ServiceCategory:
    cat = db.session.get(ServiceCategory, category_id)
    if cat is None:
        raise AppError("NOT_FOUND", "Service category not found.", 404)

    changes: dict[str, Any] = {}
    if description is not None:
        cat.description = description.strip()
        changes["description"] = cat.description
    if requires_quotation is not None:
        cat.requires_quotation = bool(requires_quotation)
        changes["requires_quotation"] = cat.requires_quotation
    if is_active is not None:
        cat.is_active = bool(is_active)
        changes["is_active"] = cat.is_active

    log_audit(
        actor_user_id=admin_user_id,
        action="CATEGORY_UPDATED",
        entity_type="ServiceCategory",
        entity_id=cat.id,
        metadata=changes,
        commit=False,
    )
    db.session.commit()
    return cat
