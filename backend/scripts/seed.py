"""Idempotent Bengaluru demo data seed script (fake demonstration data only)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.extensions import db
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import Vehicle
from app.models.user import User
from app.services.auth_service import hash_password

DEMO_USERS = [
    ("Asha Customer", "customer@roadresq.demo", "9000000001", "DemoPass123!", "CUSTOMER"),
    ("Kiran Customer", "kiran.customer@roadresq.demo", "9000000004", "DemoPass123!", "CUSTOMER"),
    ("Ravi Provider", "provider@roadresq.demo", "9000000002", "DemoPass123!", "PROVIDER"),
    ("Suresh Rescue", "koramangala.provider@roadresq.demo", "9000000005", "DemoPass123!", "PROVIDER"),
    ("Meena Roadside", "whitefield.provider@roadresq.demo", "9000000006", "DemoPass123!", "PROVIDER"),
    ("Anand Pending", "pending.provider@roadresq.demo", "9000000007", "DemoPass123!", "PROVIDER"),
    ("Admin User", "admin@roadresq.demo", "9000000003", "DemoPass123!", "ADMIN"),
]

DEFAULT_CATEGORIES = [
    ("Puncture Repair", "Tyre puncture repair and spare wheel assistance", False),
    ("Battery Assistance", "Jump-start and battery check", False),
    ("Mechanic", "On-spot mechanical inspection and minor repair", True),
    ("Towing", "Vehicle towing to nearest workshop", True),
    ("Emergency Fuel", "Emergency fuel delivery", False),
]

DEMO_PROVIDERS = [
    {
        "email": "provider@roadresq.demo",
        "business_name": "Indiranagar Auto Aid",
        "address": "100 Feet Road, Indiranagar, Bengaluru",
        "verification_status": "APPROVED",
        "availability_status": "AVAILABLE",
        "areas": [("560038", "Indiranagar"), ("560001", "MG Road")],
        "services": [
            ("Puncture Repair", 25000, 50000),
            ("Battery Assistance", 40000, 70000),
            ("Mechanic", 50000, 150000),
        ],
    },
    {
        "email": "koramangala.provider@roadresq.demo",
        "business_name": "Koramangala Rescue Works",
        "address": "80 Feet Road, Koramangala 4th Block, Bengaluru",
        "verification_status": "APPROVED",
        "availability_status": "AVAILABLE",
        "areas": [("560034", "Koramangala"), ("560011", "Jayanagar"), ("560038", "Indiranagar")],
        "services": [
            ("Puncture Repair", 30000, 55000),
            ("Towing", 120000, 250000),
            ("Emergency Fuel", 35000, 60000),
        ],
    },
    {
        "email": "whitefield.provider@roadresq.demo",
        "business_name": "Whitefield Roadside Crew",
        "address": "ITPL Main Road, Whitefield, Bengaluru",
        "verification_status": "APPROVED",
        "availability_status": "AVAILABLE",
        "areas": [("560066", "Whitefield")],
        "services": [
            ("Battery Assistance", 45000, 75000),
            ("Mechanic", 60000, 180000),
            ("Towing", 140000, 280000),
        ],
    },
    {
        "email": "pending.provider@roadresq.demo",
        "business_name": "Jayanagar Pending Garage",
        "address": "4th Block, Jayanagar, Bengaluru",
        "verification_status": "PENDING_VERIFICATION",
        "availability_status": "OFFLINE",
        "areas": [],
        "services": [],
    },
]


def seed_data() -> None:
    """Populate idempotent Bengaluru demo data within an active app context."""
    users_by_email: dict[str, User] = {}
    for name, email, phone, password, role in DEMO_USERS:
        u = db.session.query(User).filter(User.email == email).first()
        if u is None:
            u = User(
                name=name,
                email=email,
                phone=phone,
                password_hash=hash_password(password),
                role=role,
                account_status="ACTIVE",
            )
            db.session.add(u)
            db.session.flush()
        users_by_email[email] = u

    cats_by_name: dict[str, ServiceCategory] = {}
    for name, desc, req_q in DEFAULT_CATEGORIES:
        cat = db.session.query(ServiceCategory).filter(ServiceCategory.name == name).first()
        if cat is None:
            cat = ServiceCategory(
                name=name,
                description=desc,
                requires_quotation=req_q,
                is_active=True,
            )
            db.session.add(cat)
            db.session.flush()
        cats_by_name[name] = cat

    # Seed vehicles for demo customers
    cust1 = users_by_email["customer@roadresq.demo"]
    if db.session.query(Vehicle.id).filter(Vehicle.customer_id == cust1.id).first() is None:
        db.session.add_all(
            [
                Vehicle(
                    customer_id=cust1.id,
                    vehicle_type="TWO_WHEELER",
                    make="Honda",
                    model="Activa 6G",
                    registration_number="KA01AB1234",
                    is_active=True,
                ),
                Vehicle(
                    customer_id=cust1.id,
                    vehicle_type="FOUR_WHEELER",
                    make="Maruti",
                    model="Baleno",
                    registration_number="KA03CD5678",
                    is_active=True,
                ),
            ]
        )

    cust2 = users_by_email["kiran.customer@roadresq.demo"]
    if db.session.query(Vehicle.id).filter(Vehicle.customer_id == cust2.id).first() is None:
        db.session.add(
            Vehicle(
                customer_id=cust2.id,
                vehicle_type="FOUR_WHEELER",
                make="Hyundai",
                model="i20",
                registration_number="KA05EF9012",
                is_active=True,
            )
        )

    # Seed providers, areas, and services
    for pdata in DEMO_PROVIDERS:
        u = users_by_email[pdata["email"]]
        profile = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == u.id).first()
        if profile is None:
            profile = ProviderProfile(
                user_id=u.id,
                business_name=pdata["business_name"],
                address=pdata["address"],
                verification_status=pdata["verification_status"],
                availability_status=pdata["availability_status"],
            )
            db.session.add(profile)
            db.session.flush()

        for pin, loc in pdata["areas"]:
            if (
                db.session.query(ProviderArea.id)
                .filter(ProviderArea.provider_id == profile.id, ProviderArea.pin_code == pin)
                .first()
                is None
            ):
                db.session.add(
                    ProviderArea(provider_id=profile.id, pin_code=pin, locality=loc, is_active=True)
                )

        for cat_name, pmin, pmax in pdata["services"]:
            cat = cats_by_name[cat_name]
            if (
                db.session.query(ProviderService.id)
                .filter(
                    ProviderService.provider_id == profile.id,
                    ProviderService.category_id == cat.id,
                )
                .first()
                is None
            ):
                db.session.add(
                    ProviderService(
                        provider_id=profile.id,
                        category_id=cat.id,
                        indicative_min_price=pmin,
                        indicative_max_price=pmax,
                        is_active=True,
                    )
                )

    db.session.commit()


def seed() -> None:
    app = create_app()
    with app.app_context():
        seed_data()
        print("Stage 6 Bengaluru demo seed complete.")


if __name__ == "__main__":
    seed()
