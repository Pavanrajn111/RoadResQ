"""Server-side input validators for authentication and core payloads."""

from __future__ import annotations

import re
from typing import Any

from app.errors import AppError

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^\+?[0-9]{10,15}$")
SELF_REGISTER_ROLES = {"CUSTOMER", "PROVIDER"}


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_register_payload(data: dict[str, Any] | None) -> dict[str, str]:
    """Validate and normalize registration fields."""
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be valid input.", 400)

    errors: dict[str, list[str]] = {}

    name = str(data.get("name") or "").strip()
    if len(name) < 2 or len(name) > 120:
        errors["name"] = ["Name must be between 2 and 120 characters."]

    email = normalize_email(str(data.get("email") or ""))
    if not email or len(email) > 255 or not _EMAIL_RE.match(email):
        errors["email"] = ["Enter a valid email address."]

    phone = re.sub(r"[\s\-()]", "", str(data.get("phone") or "").strip())
    if not _PHONE_RE.match(phone):
        errors["phone"] = ["Enter a valid 10 to 15 digit phone number."]

    password = str(data.get("password") or "")
    if len(password) < 8 or len(password) > 128:
        errors["password"] = ["Password must be between 8 and 128 characters."]

    role = str(data.get("role") or "CUSTOMER").strip().upper()
    if role not in SELF_REGISTER_ROLES:
        errors["role"] = ["Role must be CUSTOMER or PROVIDER."]

    if errors:
        raise AppError("VALIDATION_ERROR", "Validation failed.", 422, errors)

    return {
        "name": name,
        "email": email,
        "phone": phone,
        "password": password,
        "role": role,
    }


def validate_login_payload(data: dict[str, Any] | None) -> dict[str, str]:
    """Validate and normalize login fields."""
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be valid input.", 400)

    errors: dict[str, list[str]] = {}

    email = normalize_email(str(data.get("email") or ""))
    if not email or not _EMAIL_RE.match(email):
        errors["email"] = ["Enter a valid email address."]

    password = str(data.get("password") or "")
    if not password:
        errors["password"] = ["Password is required."]

    if errors:
        raise AppError("VALIDATION_ERROR", "Validation failed.", 422, errors)

    return {"email": email, "password": password}


def validate_new_password(value: Any) -> str:
    """Validate a new password without leaking it in validation details."""
    password = str(value or "")
    if len(password) < 8 or len(password) > 128:
        raise AppError(
            "VALIDATION_ERROR",
            "Password must be between 8 and 128 characters.",
            422,
            {"new_password": ["Password must be between 8 and 128 characters."]},
        )
    return password


_PIN_RE = re.compile(r"^[1-9][0-9]{5}$")


def validate_pin_code(pin_code: str) -> str:
    """Validate a 6-digit Indian PIN code."""
    pin = str(pin_code or "").strip()
    if not _PIN_RE.match(pin):
        raise AppError(
            "VALIDATION_ERROR",
            "Validation failed.",
            422,
            {"pin_code": ["PIN code must be a valid 6-digit number."]},
        )
    return pin


def validate_provider_profile_payload(data: dict[str, Any] | None) -> dict[str, str]:
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be valid input.", 400)
    errors: dict[str, list[str]] = {}
    business_name = str(data.get("business_name") or "").strip()
    address = str(data.get("address") or "").strip()
    if len(business_name) < 2 or len(business_name) > 150:
        errors["business_name"] = ["Business name must be between 2 and 150 characters."]
    if len(address) < 5 or len(address) > 255:
        errors["address"] = ["Address must be between 5 and 255 characters."]
    if errors:
        raise AppError("VALIDATION_ERROR", "Validation failed.", 422, errors)
    return {"business_name": business_name, "address": address}


def validate_provider_service_payload(data: dict[str, Any] | None) -> dict[str, int]:
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be valid input.", 400)
    errors: dict[str, list[str]] = {}
    try:
        category_id = int(data.get("category_id"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        category_id = 0
        errors["category_id"] = ["Valid category_id is required."]

    try:
        min_price = int(data.get("indicative_min_price"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        min_price = -1
        errors["indicative_min_price"] = ["indicative_min_price must be an integer (paise)."]

    try:
        max_price = int(data.get("indicative_max_price"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        max_price = -1
        errors["indicative_max_price"] = ["indicative_max_price must be an integer (paise)."]

    if min_price < 0:
        errors.setdefault("indicative_min_price", []).append("Price cannot be negative.")
    if max_price < min_price:
        errors.setdefault("indicative_max_price", []).append(
            "Maximum price must be greater than or equal to minimum price."
        )

    if errors:
        raise AppError("VALIDATION_ERROR", "Validation failed.", 422, errors)

    return {
        "category_id": category_id,
        "indicative_min_price": min_price,
        "indicative_max_price": max_price,
    }


def validate_provider_area_payload(data: dict[str, Any] | None) -> dict[str, str]:
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be valid input.", 400)
    errors: dict[str, list[str]] = {}
    pin = str(data.get("pin_code") or "").strip()
    if not _PIN_RE.match(pin):
        errors["pin_code"] = ["PIN code must be a valid 6-digit number."]
    locality = str(data.get("locality") or "").strip()
    if len(locality) < 2 or len(locality) > 120:
        errors["locality"] = ["Locality must be between 2 and 120 characters."]
    if errors:
        raise AppError("VALIDATION_ERROR", "Validation failed.", 422, errors)
    return {"pin_code": pin, "locality": locality}


def validate_category_payload(data: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be valid input.", 400)
    name = str(data.get("name") or "").strip()
    description = str(data.get("description") or "").strip()
    if len(name) < 2 or len(name) > 80:
        raise AppError(
            "VALIDATION_ERROR",
            "Validation failed.",
            422,
            {"name": ["Category name must be between 2 and 80 characters."]},
        )
    req_q = data.get("requires_quotation", False)
    if isinstance(req_q, str):
        req_q = req_q.lower() in {"1", "true", "yes", "on"}
    return {
        "name": name,
        "description": description[:255],
        "requires_quotation": bool(req_q),
    }


def validate_vehicle_payload(data: dict[str, Any] | None) -> dict[str, str]:
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be valid input.", 400)
    errors: dict[str, list[str]] = {}
    vtype = str(data.get("vehicle_type") or "").strip().upper()
    if vtype not in {"TWO_WHEELER", "FOUR_WHEELER"}:
        errors["vehicle_type"] = ["Vehicle type must be TWO_WHEELER or FOUR_WHEELER."]
    make = str(data.get("make") or "").strip()
    if len(make) < 1 or len(make) > 60:
        errors["make"] = ["Make is required (max 60 chars)."]
    model = str(data.get("model") or "").strip()
    if len(model) < 1 or len(model) > 60:
        errors["model"] = ["Model is required (max 60 chars)."]
    reg = str(data.get("registration_number") or "").strip().upper()
    if len(reg) < 4 or len(reg) > 20:
        errors["registration_number"] = ["Registration number must be 4 to 20 characters."]
    if errors:
        raise AppError("VALIDATION_ERROR", "Validation failed.", 422, errors)
    return {
        "vehicle_type": vtype,
        "make": make,
        "model": model,
        "registration_number": reg,
    }


def validate_breakdown_request_payload(data: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be valid input.", 400)
    errors: dict[str, list[str]] = {}

    try:
        vehicle_id = int(data.get("vehicle_id"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        vehicle_id = 0
        errors["vehicle_id"] = ["Valid vehicle_id is required."]

    try:
        category_id = int(data.get("category_id"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        category_id = 0
        errors["category_id"] = ["Valid category_id is required."]

    pin = str(data.get("pin_code") or "").strip()
    if not _PIN_RE.match(pin):
        errors["pin_code"] = ["PIN code must be a valid 6-digit number."]

    locality = str(data.get("locality") or "").strip()
    if len(locality) < 2 or len(locality) > 120:
        errors["locality"] = ["Locality must be between 2 and 120 characters."]

    landmark = str(data.get("landmark") or "").strip()
    if len(landmark) < 2 or len(landmark) > 150:
        errors["landmark"] = ["Landmark must be between 2 and 150 characters."]

    description = str(data.get("description") or "").strip()
    if len(description) < 5 or len(description) > 1000:
        errors["description"] = ["Problem description must be between 5 and 1000 characters."]

    if errors:
        raise AppError("VALIDATION_ERROR", "Validation failed.", 422, errors)

    return {
        "vehicle_id": vehicle_id,
        "category_id": category_id,
        "pin_code": pin,
        "locality": locality,
        "landmark": landmark,
        "description": description,
    }
