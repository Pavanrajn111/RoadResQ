"""Stage U5 tests: admin dashboard, verification filter, user/provider management, request monitor & CSV."""

from __future__ import annotations

from app.extensions import db
from app.models.audit import AuditLog
from app.models.provider import ProviderProfile, ServiceCategory
from app.models.request import BreakdownRequest, Vehicle
from app.models.user import User
from app.services.auth_service import hash_password, register_user


def test_admin_u5_management_filters_and_csv_export(app, client):
    with app.app_context():
        cust = register_user(name="U5Cust", email="u5c@example.com", phone="9000000051", password="Password123!")
        prov_u = register_user(name="U5Prov", email="u5p@example.com", phone="9000000052", password="Password123!", role="PROVIDER")
        admin = User(
            name="U5Admin",
            email="u5a@example.com",
            phone="9000000053",
            password_hash=hash_password("Password123!"),
            role="ADMIN",
            account_status="ACTIVE",
        )
        db.session.add(admin)
        cat = ServiceCategory(name="TowingU5", description="Tow", requires_quotation=True)
        db.session.add(cat)
        db.session.flush()

        prov = ProviderProfile(user_id=prov_u.id, business_name="Indiranagar Tow", address="100ft Road", verification_status="PENDING_VERIFICATION")
        db.session.add(prov)
        v = Vehicle(customer_id=cust.id, vehicle_type="FOUR_WHEELER", make="Tata", model="Nexon", registration_number="KA01U501")
        db.session.add(v)
        db.session.flush()
        db.session.add(
            BreakdownRequest(
                reference_number="RRQ-20261205-U5TEST",
                customer_id=cust.id,
                vehicle_id=v.id,
                category_id=cat.id,
                pin_code="560038",
                locality="Indiranagar",
                landmark="Metro",
                description="Needs towing",
                status="PENDING",
            )
        )
        db.session.commit()
        cust_id = cust.id

    # Non-admin blocked (403)
    client.post("/login", data={"email": "u5c@example.com", "password": "Password123!"})
    assert client.get("/admin/users").status_code == 403
    assert client.get("/admin/providers").status_code == 403
    assert client.get("/admin/requests/export.csv").status_code == 403
    client.post("/logout")

    # Admin login
    client.post("/login", data={"email": "u5a@example.com", "password": "Password123!"})

    assert "Pending Providers" in client.get("/admin/dashboard").get_data(as_text=True)
    verification_page = client.get("/admin/verification?status=PENDING_VERIFICATION").get_data(as_text=True)
    providers_page = client.get("/admin/providers?q=Indiranagar").get_data(as_text=True)
    assert "Indiranagar Tow" in verification_page
    assert "Waiting for approval" in verification_page
    assert "Indiranagar Tow" in providers_page
    assert "Waiting for approval" in providers_page

    # Suspend & reactivate user -> audit logged
    client.post("/admin/users", data={"user_id": str(cust_id), "action": "suspend"})
    with app.app_context():
        assert db.session.get(User, cust_id).account_status == "SUSPENDED"
        assert db.session.query(AuditLog).filter(AuditLog.action == "USER_SUSPEND").count() == 1

    client.post("/admin/users", data={"user_id": str(cust_id), "action": "activate"})
    with app.app_context():
        assert db.session.get(User, cust_id).account_status == "ACTIVE"

    # Request monitor & CSV export
    mon = client.get("/admin/requests?q=560038").get_data(as_text=True)
    assert "RRQ-20261205-U5TEST" in mon

    csv_resp = client.get("/admin/requests/export.csv?status=PENDING")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    assert "RRQ-20261205-U5TEST" in csv_resp.get_data(as_text=True)
