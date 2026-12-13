"""Idempotent Bengaluru demo data seed script (fake demonstration data only)."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.extensions import db
from app.models.complaint import Complaint
from app.models.notification import Notification
from app.models.provider import ProviderArea, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import (
    BreakdownRequest,
    ProviderAttempt,
    Quotation,
    RequestStatusHistory,
    Review,
    Vehicle,
)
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

    db.session.flush()

    # Seed multi-state demo requests, provider attempts, status history, quotation, review & notifications
    now = datetime.now(timezone.utc)
    vehicles_by_reg = {v.registration_number: v for v in Vehicle.query.all()}
    profiles_by_email = {
        email: ProviderProfile.query.filter_by(user_id=users_by_email[email].id).first()
        for email in (
            "provider@roadresq.demo",
            "koramangala.provider@roadresq.demo",
            "whitefield.provider@roadresq.demo",
        )
    }

    def ensure_notification(
        user_id: int,
        event_type: str,
        title: str,
        message: str,
        entity_type: str,
        entity_id: int,
        is_read: bool = False,
    ) -> None:
        exists = (
            db.session.query(Notification.id)
            .filter(
                Notification.user_id == user_id,
                Notification.event_type == event_type,
                Notification.entity_type == entity_type,
                Notification.entity_id == entity_id,
            )
            .first()
        )
        if exists is None:
            db.session.add(
                Notification(
                    user_id=user_id,
                    event_type=event_type,
                    title=title,
                    message=message,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    is_read=is_read,
                )
            )

    asha = users_by_email["customer@roadresq.demo"]
    kiran = users_by_email["kiran.customer@roadresq.demo"]
    ravi_profile = profiles_by_email["provider@roadresq.demo"]
    suresh_profile = profiles_by_email["koramangala.provider@roadresq.demo"]
    meena_profile = profiles_by_email["whitefield.provider@roadresq.demo"]

    # 1. PENDING request with active OFFERED attempt
    if BreakdownRequest.query.filter_by(reference_number="RRQ-DEMO-PEND01").first() is None:
        req_pend = BreakdownRequest(
            reference_number="RRQ-DEMO-PEND01",
            customer_id=asha.id,
            vehicle_id=vehicles_by_reg["KA01AB1234"].id,
            category_id=cats_by_name["Puncture Repair"].id,
            pin_code="560034",
            locality="Koramangala",
            landmark="Near Sony World Signal",
            description="Rear left tyre flat; spare wheel is in the boot.",
            status="PENDING",
        )
        db.session.add(req_pend)
        db.session.flush()
        db.session.add(
            ProviderAttempt(
                request_id=req_pend.id,
                provider_id=ravi_profile.id,
                outcome="OFFERED",
                offered_at=now - timedelta(minutes=2),
                expires_at=now + timedelta(minutes=13),
            )
        )
        db.session.add(
            RequestStatusHistory(
                request_id=req_pend.id,
                old_status=None,
                new_status="PENDING",
                actor_user_id=asha.id,
                note="Request submitted by customer",
            )
        )
        ensure_notification(
            ravi_profile.user_id,
            "REQUEST_OFFERED",
            "New Puncture Repair request",
            "RRQ-DEMO-PEND01 in Koramangala (560034) is waiting for your response.",
            "request",
            req_pend.id,
        )

    # 2. ACCEPTED request with REJECTED -> ACCEPTED attempt history & PROPOSED quotation
    if BreakdownRequest.query.filter_by(reference_number="RRQ-DEMO-ACPT01").first() is None:
        req_acpt = BreakdownRequest(
            reference_number="RRQ-DEMO-ACPT01",
            customer_id=kiran.id,
            vehicle_id=vehicles_by_reg["KA05EF9012"].id,
            category_id=cats_by_name["Mechanic"].id,
            pin_code="560066",
            locality="Whitefield",
            landmark="ITPL Main Road",
            description="Engine stalling at idle after warning light came on.",
            assigned_provider_id=meena_profile.id,
            status="ACCEPTED",
        )
        db.session.add(req_acpt)
        db.session.flush()
        db.session.add_all(
            [
                ProviderAttempt(
                    request_id=req_acpt.id,
                    provider_id=ravi_profile.id,
                    outcome="REJECTED",
                    offered_at=now - timedelta(minutes=30),
                    expires_at=now - timedelta(minutes=15),
                    responded_at=now - timedelta(minutes=26),
                    rejection_reason="Currently occupied in Indiranagar",
                ),
                ProviderAttempt(
                    request_id=req_acpt.id,
                    provider_id=meena_profile.id,
                    outcome="ACCEPTED",
                    offered_at=now - timedelta(minutes=25),
                    expires_at=now - timedelta(minutes=10),
                    responded_at=now - timedelta(minutes=22),
                ),
            ]
        )
        db.session.add_all(
            [
                RequestStatusHistory(
                    request_id=req_acpt.id,
                    old_status=None,
                    new_status="PENDING",
                    actor_user_id=kiran.id,
                    note="Request submitted",
                ),
                RequestStatusHistory(
                    request_id=req_acpt.id,
                    old_status="PENDING",
                    new_status="ACCEPTED",
                    actor_user_id=meena_profile.user_id,
                    note="Accepted by Whitefield Roadside Care",
                ),
            ]
        )
        db.session.add(
            Quotation(
                request_id=req_acpt.id,
                provider_id=meena_profile.id,
                version=1,
                amount=120000,
                currency="INR",
                notes="On-spot diagnostic scan and minor fuel-line adjustment",
                status="PROPOSED",
            )
        )
        ensure_notification(
            kiran.id,
            "QUOTATION_PROPOSED",
            "Quotation received",
            "Whitefield Roadside Care proposed a quotation of INR 1,200 for RRQ-DEMO-ACPT01.",
            "request",
            req_acpt.id,
        )

    # 3. ON_THE_WAY request
    if BreakdownRequest.query.filter_by(reference_number="RRQ-DEMO-OTW01").first() is None:
        req_otw = BreakdownRequest(
            reference_number="RRQ-DEMO-OTW01",
            customer_id=asha.id,
            vehicle_id=vehicles_by_reg["KA01AB1234"].id,
            category_id=cats_by_name["Battery Assistance"].id,
            pin_code="560038",
            locality="Indiranagar",
            landmark="100 Feet Road near CMH",
            description="Battery completely drained; needs jump-start.",
            assigned_provider_id=ravi_profile.id,
            status="ON_THE_WAY",
        )
        db.session.add(req_otw)
        db.session.flush()
        db.session.add(
            ProviderAttempt(
                request_id=req_otw.id,
                provider_id=ravi_profile.id,
                outcome="ACCEPTED",
                offered_at=now - timedelta(minutes=20),
                expires_at=now - timedelta(minutes=5),
                responded_at=now - timedelta(minutes=18),
            )
        )
        db.session.add_all(
            [
                RequestStatusHistory(
                    request_id=req_otw.id,
                    old_status=None,
                    new_status="PENDING",
                    actor_user_id=asha.id,
                    note="Request submitted",
                ),
                RequestStatusHistory(
                    request_id=req_otw.id,
                    old_status="PENDING",
                    new_status="ACCEPTED",
                    actor_user_id=ravi_profile.user_id,
                    note="Accepted by Bengaluru Quick Assist",
                ),
                RequestStatusHistory(
                    request_id=req_otw.id,
                    old_status="ACCEPTED",
                    new_status="ON_THE_WAY",
                    actor_user_id=ravi_profile.user_id,
                    note="Technician dispatched",
                ),
            ]
        )
        ensure_notification(
            asha.id,
            "STATUS_CHANGED",
            "Provider is on the way",
            "Bengaluru Quick Assist is on the way for RRQ-DEMO-OTW01.",
            "request",
            req_otw.id,
        )

    # 4. COMPLETED request with ACCEPTED quotation and Review
    if BreakdownRequest.query.filter_by(reference_number="RRQ-DEMO-COMP01").first() is None:
        req_comp = BreakdownRequest(
            reference_number="RRQ-DEMO-COMP01",
            customer_id=asha.id,
            vehicle_id=vehicles_by_reg["KA01AB1234"].id,
            category_id=cats_by_name["Towing"].id,
            pin_code="560034",
            locality="Koramangala",
            landmark="Forum Mall Basement Exit",
            description="Clutch pedal stuck; requires flatbed tow to service centre.",
            assigned_provider_id=suresh_profile.id,
            status="COMPLETED",
        )
        db.session.add(req_comp)
        db.session.flush()
        db.session.add(
            ProviderAttempt(
                request_id=req_comp.id,
                provider_id=suresh_profile.id,
                outcome="ACCEPTED",
                offered_at=now - timedelta(days=2, minutes=40),
                expires_at=now - timedelta(days=2, minutes=25),
                responded_at=now - timedelta(days=2, minutes=36),
            )
        )
        for old_s, new_s, actor_id, note in [
            (None, "PENDING", asha.id, "Request submitted"),
            ("PENDING", "ACCEPTED", suresh_profile.user_id, "Accepted by Koramangala Rescue Hub"),
            ("ACCEPTED", "ON_THE_WAY", suresh_profile.user_id, "Flatbed truck dispatched"),
            ("ON_THE_WAY", "WORK_STARTED", suresh_profile.user_id, "Vehicle loading started"),
            ("WORK_STARTED", "COMPLETED", suresh_profile.user_id, "Delivered safely to service centre"),
        ]:
            db.session.add(
                RequestStatusHistory(
                    request_id=req_comp.id,
                    old_status=old_s,
                    new_status=new_s,
                    actor_user_id=actor_id,
                    note=note,
                )
            )
        db.session.add(
            Quotation(
                request_id=req_comp.id,
                provider_id=suresh_profile.id,
                version=1,
                amount=180000,
                currency="INR",
                notes="Flatbed tow within 10 km radius",
                status="ACCEPTED",
                decided_at=now - timedelta(days=2, minutes=30),
            )
        )
        db.session.add(
            Review(
                request_id=req_comp.id,
                customer_id=asha.id,
                provider_id=suresh_profile.id,
                rating=5,
                comment="Clear communication and careful flatbed loading.",
            )
        )
        if suresh_profile.rating_count == 0:
            suresh_profile.rating_avg = 5.0
            suresh_profile.rating_count = 1
        ensure_notification(
            asha.id,
            "STATUS_CHANGED",
            "Service completed",
            "RRQ-DEMO-COMP01 has been marked completed.",
            "request",
            req_comp.id,
            is_read=True,
        )

    completed_demo = BreakdownRequest.query.filter_by(reference_number="RRQ-DEMO-COMP01").first()
    if completed_demo is not None and Complaint.query.filter_by(
        request_id=completed_demo.id,
        reporter_user_id=asha.id,
        subject="Arrival time follow-up",
    ).first() is None:
        db.session.add(
            Complaint(
                request_id=completed_demo.id,
                reporter_user_id=asha.id,
                subject="Arrival time follow-up",
                description="Please review the arrival-time estimate and communication for this completed demo service.",
                status="IN_REVIEW",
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
