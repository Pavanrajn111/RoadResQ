"""Idempotent demo data seed script (Stage 2: fake users, categories, and demo provider)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.user import User
from app.services.auth_service import hash_password

DEMO_USERS = [
    ("Asha Customer", "customer@roadresq.demo", "9000000001", "DemoPass123!", "CUSTOMER"),
    ("Ravi Provider", "provider@roadresq.demo", "9000000002", "DemoPass123!", "PROVIDER"),
    ("Admin User", "admin@roadresq.demo", "9000000003", "DemoPass123!", "ADMIN"),
]

DEFAULT_CATEGORIES = [
    ("Puncture Repair", "Tyre puncture repair and spare wheel assistance", False),
    ("Battery Assistance", "Jump-start and battery check", False),
    ("Mechanic", "On-spot mechanical inspection and minor repair", True),
    ("Towing", "Vehicle towing to nearest workshop", True),
    ("Emergency Fuel", "Emergency fuel delivery", False),
]


def seed() -> None:
    app = create_app()
    with app.app_context():
        for name, email, phone, password, role in DEMO_USERS:
            if db.session.query(User.id).filter(User.email == email).first() is None:
                db.session.add(
                    User(
                        name=name,
                        email=email,
                        phone=phone,
                        password_hash=hash_password(password),
                        role=role,
                        account_status="ACTIVE",
                    )
                )
        db.session.flush()

        for name, desc, req_q in DEFAULT_CATEGORIES:
            if db.session.query(ServiceCategory.id).filter(ServiceCategory.name == name).first() is None:
                db.session.add(
                    ServiceCategory(
                        name=name,
                        description=desc,
                        requires_quotation=req_q,
                        is_active=True,
                    )
                )
        db.session.flush()

        prov_user = db.session.query(User).filter(User.email == "provider@roadresq.demo").first()
        if prov_user is not None:
            profile = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == prov_user.id).first()
            if profile is None:
                profile = ProviderProfile(
                    user_id=prov_user.id,
                    business_name="Indiranagar Auto Aid",
                    address="100 Feet Road, Indiranagar, Bengaluru",
                    verification_status="APPROVED",
                    availability_status="AVAILABLE",
                )
                db.session.add(profile)
                db.session.flush()

            if db.session.query(ProviderArea.id).filter(ProviderArea.provider_id == profile.id).first() is None:
                db.session.add(
                    ProviderArea(provider_id=profile.id, pin_code="560038", locality="Indiranagar", is_active=True)
                )

            puncture = db.session.query(ServiceCategory).filter(ServiceCategory.name == "Puncture Repair").first()
            if puncture and db.session.query(ProviderService.id).filter(
                ProviderService.provider_id == profile.id,
                ProviderService.category_id == puncture.id,
            ).first() is None:
                db.session.add(
                    ProviderService(
                        provider_id=profile.id,
                        category_id=puncture.id,
                        indicative_min_price=25000,
                        indicative_max_price=50000,
                        is_active=True,
                    )
                )

        db.session.commit()
        print("Stage 2 seed complete.")


if __name__ == "__main__":
    seed()
