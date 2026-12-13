"""Customer profile, vehicle, and breakdown request services (Stage 3)."""

from __future__ import annotations

import secrets
import string
from datetime import datetime, timezone

from werkzeug.datastructures import FileStorage

from app.errors import AppError
from app.extensions import db
from app.models.provider import ProviderProfile, ServiceCategory
from app.models.request import BreakdownRequest, CustomerProfile, ProviderAttempt, Vehicle
from app.models.user import User
from app.services.authz import require_owner_or_assigned
from app.services.idempotency import check_idempotency, compute_request_hash, store_idempotency
from app.services.notifications import create_notification
from app.services.uploads import validate_and_save_photo

_REF_ALPHABET = string.ascii_uppercase + string.digits


def generate_reference_number() -> str:
    """Generate a unique human-readable reference number: RRQ-YYYYMMDD-XXXXXX."""
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    for _ in range(10):
        suffix = "".join(secrets.choice(_REF_ALPHABET) for _ in range(6))
        ref = f"RRQ-{date_part}-{suffix}"
        if db.session.query(BreakdownRequest.id).filter(BreakdownRequest.reference_number == ref).first() is None:
            return ref
    raise AppError("INTERNAL_SERVER_ERROR", "Could not generate unique reference number.", 500)


def get_or_create_customer_profile(user_id: int) -> CustomerProfile:
    prof = db.session.query(CustomerProfile).filter(CustomerProfile.user_id == user_id).first()
    if prof is None:
        prof = CustomerProfile(user_id=user_id)
        db.session.add(prof)
        db.session.commit()
    return prof


def update_customer_profile(
    user: User,
    *,
    name: str | None = None,
    phone: str | None = None,
    preferred_area: str | None = None,
    emergency_contact: str | None = None,
) -> tuple[User, CustomerProfile]:
    if name is not None:
        clean_name = name.strip()
        if len(clean_name) < 2 or len(clean_name) > 120:
            raise AppError("VALIDATION_ERROR", "Invalid name.", 422, {"name": ["Must be 2 to 120 chars."]})
        user.name = clean_name
    if phone is not None:
        user.phone = phone.strip()

    prof = db.session.query(CustomerProfile).filter(CustomerProfile.user_id == user.id).first()
    if prof is None:
        prof = CustomerProfile(user_id=user.id)
        db.session.add(prof)
    if preferred_area is not None:
        prof.preferred_area = preferred_area.strip()[:120] or None
    if emergency_contact is not None:
        prof.emergency_contact = emergency_contact.strip()[:30] or None

    db.session.commit()
    return user, prof


def create_vehicle(
    *, customer_id: int, vehicle_type: str, make: str, model: str, registration_number: str
) -> Vehicle:
    vehicle = Vehicle(
        customer_id=customer_id,
        vehicle_type=vehicle_type,
        make=make,
        model=model,
        registration_number=registration_number,
        is_active=True,
    )
    db.session.add(vehicle)
    db.session.commit()
    return vehicle


def get_owned_vehicle(vehicle_id: int, user: User) -> Vehicle:
    vehicle = db.session.get(Vehicle, vehicle_id)
    if vehicle is None or not vehicle.is_active:
        raise AppError("NOT_FOUND", "Vehicle not found.", 404)
    require_owner_or_assigned(owner_user_id=vehicle.customer_id, allow_admin=False, user=user)
    return vehicle


def update_vehicle(
    vehicle: Vehicle, *, vehicle_type: str, make: str, model: str, registration_number: str
) -> Vehicle:
    vehicle.vehicle_type = vehicle_type
    vehicle.make = make
    vehicle.model = model
    vehicle.registration_number = registration_number
    db.session.commit()
    return vehicle


def deactivate_vehicle(vehicle: Vehicle) -> None:
    vehicle.is_active = False
    db.session.commit()


def create_breakdown_request(
    *,
    customer: User,
    vehicle_id: int,
    category_id: int,
    pin_code: str,
    locality: str,
    landmark: str,
    description: str,
    photo_file: FileStorage | None = None,
    idempotency_key: str | None = None,
) -> tuple[int, dict]:
    """Create a breakdown request atomically with idempotency support."""
    op = "create_breakdown_request"
    req_hash = compute_request_hash(
        {
            "vehicle_id": vehicle_id,
            "category_id": category_id,
            "pin_code": pin_code,
            "locality": locality,
            "landmark": landmark,
            "description": description,
            "has_photo": bool(photo_file and photo_file.filename),
        }
    )

    cached = check_idempotency(
        user_id=customer.id,
        operation=op,
        key=idempotency_key,
        request_hash=req_hash,
    )
    if cached is not None:
        return cached

    vehicle = db.session.get(Vehicle, vehicle_id)
    if vehicle is None or not vehicle.is_active or vehicle.customer_id != customer.id:
        raise AppError(
            "VEHICLE_NOT_OWNED",
            "Selected vehicle was not found for your account.",
            404,
        )

    category = db.session.get(ServiceCategory, category_id)
    if category is None or not category.is_active:
        raise AppError(
            "CATEGORY_NOT_FOUND",
            "Selected service category is unavailable.",
            404,
        )

    photo_filename: str | None = None
    if photo_file is not None and (photo_file.filename or photo_file.content_length):
        photo_filename = validate_and_save_photo(photo_file)

    req = BreakdownRequest(
        reference_number=generate_reference_number(),
        customer_id=customer.id,
        vehicle_id=vehicle.id,
        category_id=category.id,
        pin_code=pin_code,
        locality=locality,
        landmark=landmark,
        description=description,
        photo_path=photo_filename,
        status="PENDING",
    )
    db.session.add(req)
    db.session.flush()

    body = req.to_dict()
    create_notification(
        user_id=customer.id,
        event_type="REQUEST_SUBMITTED",
        title="Request Submitted",
        message=f"Breakdown request {req.reference_number} was submitted.",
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


def get_authorized_request(request_id: int, user: User) -> BreakdownRequest:
    """Return BreakdownRequest if user is owning customer, assigned provider, or admin; else 404."""
    req = db.session.get(BreakdownRequest, request_id)
    if req is None:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)

    assigned_provider_user_id: int | None = None
    if req.assigned_provider_id is not None:
        prov = db.session.get(ProviderProfile, req.assigned_provider_id)
        if prov is not None:
            assigned_provider_user_id = prov.user_id
    elif user.role == "PROVIDER":
        prov = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()
        if prov is not None:
            has_attempt = (
                db.session.query(ProviderAttempt.id)
                .filter(
                    ProviderAttempt.request_id == req.id,
                    ProviderAttempt.provider_id == prov.id,
                )
                .first()
                is not None
            )
            if has_attempt:
                assigned_provider_user_id = user.id

    require_owner_or_assigned(
        owner_user_id=req.customer_id,
        assigned_provider_user_id=assigned_provider_user_id,
        allow_admin=True,
        user=user,
    )
    return req
