"""CustomerProfile, Vehicle, BreakdownRequest, and IdempotencyRecord models (Stage 3)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.user import utcnow

VEHICLE_TYPES = ("TWO_WHEELER", "FOUR_WHEELER")
REQUEST_STATUSES = ("PENDING", "ACCEPTED", "ON_THE_WAY", "WORK_STARTED", "COMPLETED", "CANCELLED")
ATTEMPT_OUTCOMES = ("OFFERED", "ACCEPTED", "REJECTED", "NO_RESPONSE", "CANCELLED")


class CustomerProfile(db.Model):
    """Optional customer profile preferences."""

    __tablename__ = "customer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    preferred_area: Mapped[str | None] = mapped_column(String(120), nullable=True)
    emergency_contact: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class Vehicle(db.Model):
    """Customer vehicle (two-wheeler or four-wheeler) with soft-deactivation."""

    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint(
            "vehicle_type IN ('TWO_WHEELER', 'FOUR_WHEELER')",
            name="ck_vehicles_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    vehicle_type: Mapped[str] = mapped_column(String(20), nullable=False)
    make: Mapped[str] = mapped_column(String(60), nullable=False)
    model: Mapped[str] = mapped_column(String(60), nullable=False)
    registration_number: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "vehicle_type": self.vehicle_type,
            "make": self.make,
            "model": self.model,
            "registration_number": self.registration_number,
            "is_active": self.is_active,
        }


class BreakdownRequest(db.Model):
    """Roadside assistance request created by a customer."""

    __tablename__ = "breakdown_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'ON_THE_WAY', 'WORK_STARTED', 'COMPLETED', 'CANCELLED')",
            name="ck_breakdown_request_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference_number: Mapped[str] = mapped_column(
        String(24), unique=True, index=True, nullable=False
    )
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    vehicle_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("vehicles.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    category_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("service_categories.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    pin_code: Mapped[str] = mapped_column(String(6), index=True, nullable=False)
    locality: Mapped[str] = mapped_column(String(120), nullable=False)
    landmark: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    photo_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    assigned_provider_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("provider_profiles.id", ondelete="SET NULL"), index=True, nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING", index=True
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    vehicle: Mapped["Vehicle"] = relationship()
    category: Mapped["ServiceCategory"] = relationship()  # type: ignore[name-defined]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "reference_number": self.reference_number,
            "customer_id": self.customer_id,
            "vehicle_id": self.vehicle_id,
            "category_id": self.category_id,
            "pin_code": self.pin_code,
            "locality": self.locality,
            "landmark": self.landmark,
            "description": self.description,
            "has_photo": bool(self.photo_path),
            "assigned_provider_id": self.assigned_provider_id,
            "status": self.status,
            "is_demo": self.is_demo,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class IdempotencyRecord(db.Model):
    """Per-user, per-operation idempotency record with 24h TTL."""

    __tablename__ = "idempotency_records"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "operation", "idempotency_key", name="uq_idempotency_user_op_key"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    operation: Mapped[str] = mapped_column(String(60), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProviderAttempt(db.Model):
    """Tracks each provider offer/response for a breakdown request."""

    __tablename__ = "provider_attempts"
    __table_args__ = (
        UniqueConstraint("request_id", "provider_id", name="uq_attempt_request_provider"),
        CheckConstraint(
            "outcome IN ('OFFERED', 'ACCEPTED', 'REJECTED', 'NO_RESPONSE', 'CANCELLED')",
            name="ck_provider_attempt_outcome",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("breakdown_requests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("provider_profiles.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    outcome: Mapped[str] = mapped_column(String(20), nullable=False, default="OFFERED", index=True)
    offered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    provider: Mapped["ProviderProfile"] = relationship()  # type: ignore[name-defined]

    def seconds_remaining(self) -> int:
        if self.outcome != "OFFERED":
            return 0
        exp = self.expires_at if self.expires_at.tzinfo is not None else self.expires_at.replace(tzinfo=timezone.utc)
        delta = (exp - datetime.now(timezone.utc)).total_seconds()
        return max(0, int(delta))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "request_id": self.request_id,
            "provider_id": self.provider_id,
            "outcome": self.outcome,
            "offered_at": self.offered_at.isoformat() if self.offered_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "responded_at": self.responded_at.isoformat() if self.responded_at else None,
            "rejection_reason": self.rejection_reason,
            "seconds_remaining": self.seconds_remaining(),
        }


class RequestStatusHistory(db.Model):
    """Immutable audit trail of every BreakdownRequest status transition."""

    __tablename__ = "request_status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("breakdown_requests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    old_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "request_id": self.request_id,
            "old_status": self.old_status,
            "new_status": self.new_status,
            "actor_user_id": self.actor_user_id,
            "note": self.note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Quotation(db.Model):
    """Versioned provider quotation (revisions create new rows; never overwrite)."""

    __tablename__ = "quotations"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_quotations_amount_nonneg"),
        CheckConstraint(
            "status IN ('PROPOSED', 'ACCEPTED', 'DECLINED', 'SUPERSEDED', 'VOIDED')",
            name="ck_quotations_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("breakdown_requests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("provider_profiles.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PROPOSED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "request_id": self.request_id,
            "provider_id": self.provider_id,
            "version": self.version,
            "amount": self.amount,
            "currency": self.currency,
            "notes": self.notes,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
        }


class Review(db.Model):
    """Customer review for a completed request (one per request, rating 1-5)."""

    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_reviews_rating_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("breakdown_requests.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    provider_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("provider_profiles.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "request_id": self.request_id,
            "customer_id": self.customer_id,
            "provider_id": self.provider_id,
            "rating": self.rating,
            "comment": self.comment,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
