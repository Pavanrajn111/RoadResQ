"""Provider availability rules and transitions."""

from __future__ import annotations

from app.errors import AppError
from app.extensions import db
from app.models.provider import ProviderProfile


def set_provider_availability(provider: ProviderProfile, target_status: str) -> ProviderProfile:
    """Allow approved providers to toggle between AVAILABLE and OFFLINE."""
    if provider.verification_status != "APPROVED":
        raise AppError(
            "PROVIDER_NOT_APPROVED",
            "Only administrator-approved providers can change availability.",
            403,
        )

    status = (target_status or "").strip().upper()
    if status not in {"AVAILABLE", "OFFLINE"}:
        raise AppError(
            "VALIDATION_ERROR",
            "Availability status must be AVAILABLE or OFFLINE.",
            422,
            {"availability_status": ["Must be AVAILABLE or OFFLINE."]},
        )

    if provider.active_job_count >= provider.max_active_jobs and status == "AVAILABLE":
        raise AppError(
            "PROVIDER_AT_CAPACITY",
            "Cannot mark Available while at active-job capacity.",
            409,
        )

    provider.availability_status = status
    db.session.commit()
    return provider
