"""Provider, ServiceCategory, ProviderService, and ProviderArea models (Stage 2)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.user import utcnow

VERIFICATION_STATUSES = ("PENDING_VERIFICATION", "APPROVED", "REJECTED", "SUSPENDED")
AVAILABILITY_STATUSES = ("AVAILABLE", "OFFLINE", "BUSY")


class ServiceCategory(db.Model):
    """Admin-managed roadside assistance category."""

    __tablename__ = "service_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    requires_quotation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "requires_quotation": self.requires_quotation,
            "is_active": self.is_active,
        }


class ProviderProfile(db.Model):
    """Service provider business profile, verification, availability, and capacity."""

    __tablename__ = "provider_profiles"
    __table_args__ = (
        CheckConstraint(
            "verification_status IN ('PENDING_VERIFICATION', 'APPROVED', 'REJECTED', 'SUSPENDED')",
            name="ck_provider_verification_status",
        ),
        CheckConstraint(
            "availability_status IN ('AVAILABLE', 'OFFLINE', 'BUSY')",
            name="ck_provider_availability_status",
        ),
        CheckConstraint("active_job_count >= 0", name="ck_provider_active_job_nonneg"),
        CheckConstraint("max_active_jobs >= 1", name="ck_provider_max_jobs_pos"),
        CheckConstraint("rating_count >= 0", name="ck_provider_rating_count_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    business_name: Mapped[str] = mapped_column(String(150), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="PENDING_VERIFICATION", index=True
    )
    availability_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="OFFLINE", index=True
    )
    active_job_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_active_jobs: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    rating_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    rating_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0", index=True)
    verification_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    services: Mapped[list["ProviderService"]] = relationship(
        back_populates="provider", cascade="all, delete-orphan"
    )
    areas: Mapped[list["ProviderArea"]] = relationship(
        back_populates="provider", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "business_name": self.business_name,
            "address": self.address,
            "verification_status": self.verification_status,
            "availability_status": self.availability_status,
            "active_job_count": self.active_job_count,
            "max_active_jobs": self.max_active_jobs,
            "rating_avg": self.rating_avg,
            "rating_count": self.rating_count,
            "is_demo": self.is_demo,
            "verification_note": self.verification_note,
        }


class ProviderService(db.Model):
    """Service category offered by a provider with indicative prices in integer paise."""

    __tablename__ = "provider_services"
    __table_args__ = (
        UniqueConstraint("provider_id", "category_id", name="uq_provider_category"),
        CheckConstraint("indicative_min_price >= 0", name="ck_ps_min_price_nonneg"),
        CheckConstraint("indicative_max_price >= indicative_min_price", name="ck_ps_max_ge_min"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("service_categories.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    indicative_min_price: Mapped[int] = mapped_column(Integer, nullable=False)
    indicative_max_price: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    provider: Mapped["ProviderProfile"] = relationship(back_populates="services")
    category: Mapped["ServiceCategory"] = relationship()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "provider_id": self.provider_id,
            "category_id": self.category_id,
            "category_name": self.category.name if self.category else None,
            "indicative_min_price": self.indicative_min_price,
            "indicative_max_price": self.indicative_max_price,
            "is_active": self.is_active,
        }


class ProviderArea(db.Model):
    """PIN-code coverage area for a provider."""

    __tablename__ = "provider_areas"
    __table_args__ = (UniqueConstraint("provider_id", "pin_code", name="uq_provider_pin"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    pin_code: Mapped[str] = mapped_column(String(6), index=True, nullable=False)
    locality: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    provider: Mapped["ProviderProfile"] = relationship(back_populates="areas")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "provider_id": self.provider_id,
            "pin_code": self.pin_code,
            "locality": self.locality,
            "is_active": self.is_active,
        }


class ProviderDocument(db.Model):
    """Private verification document uploaded by a service provider."""

    __tablename__ = "provider_documents"
    __table_args__ = (
        CheckConstraint(
            "document_type IN ('ID', 'SHOP_PHOTO', 'LICENSE')",
            name="ck_provider_document_type",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="ck_provider_document_status",
        ),
        UniqueConstraint("provider_id", "document_type", name="uq_provider_document_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    document_type: Mapped[str] = mapped_column(String(20), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    review_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "provider_id": self.provider_id,
            "document_type": self.document_type,
            "original_filename": self.original_filename,
            "status": self.status,
            "review_note": self.review_note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
