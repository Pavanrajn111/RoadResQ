"""Stage 3 unit and integration tests: vehicles, requests, reference numbers, uploads, idempotency."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from PIL import Image

from app.errors import AppError
from app.extensions import db
from app.models.provider import ServiceCategory
from app.models.request import BreakdownRequest
from app.services.auth_service import issue_token_pair, register_user
from app.services.requests_service import generate_reference_number
from app.services.validators import validate_breakdown_request_payload, validate_vehicle_payload


def _auth_header(user):
    return {"Authorization": f"Bearer {issue_token_pair(user)['access_token']}"}


def _make_jpeg_bytes(with_exif: bool = False) -> bytes:
    img = Image.new("RGB", (64, 64), color=(11, 31, 58))
    buf = io.BytesIO()
    if with_exif:
        exif = Image.Exif()
        exif[271] = "FakeCameraMaker"
        img.save(buf, format="JPEG", exif=exif)
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Unit Tests
# ---------------------------------------------------------------------------


def test_vehicle_and_request_validators():
    v = validate_vehicle_payload(
        {"vehicle_type": "two_wheeler", "make": "Honda", "model": "Activa", "registration_number": "ka01ab1234"}
    )
    assert v["vehicle_type"] == "TWO_WHEELER"
    assert v["registration_number"] == "KA01AB1234"

    with pytest.raises(AppError):
        validate_vehicle_payload({"vehicle_type": "TRUCK", "make": "Tata", "model": "Ace", "registration_number": "KA01"})

    with pytest.raises(AppError):
        validate_breakdown_request_payload(
            {"vehicle_id": "abc", "category_id": 1, "pin_code": "123", "locality": "A", "landmark": "B", "description": "hi"}
        )


def test_reference_number_format(app):
    with app.app_context():
        ref = generate_reference_number()
        assert ref.startswith("RRQ-")
        assert len(ref) == 19  # RRQ-YYYYMMDD-XXXXXX


# ---------------------------------------------------------------------------
# Integration Tests
# ---------------------------------------------------------------------------


def test_customer_cannot_request_for_other_customers_vehicle(app, client):
    with app.app_context():
        c1 = register_user(name="C1", email="c1@example.com", phone="9000000001", password="Password123!")
        c2 = register_user(name="C2", email="c2@example.com", phone="9000000002", password="Password123!")
        cat = ServiceCategory(name="Puncture", description="Tyre", requires_quotation=False)
        db.session.add(cat)
        db.session.commit()

        c1_h = _auth_header(c1)
        c2_h = _auth_header(c2)
        cat_id = cat.id

    v_resp = client.post(
        "/api/v1/vehicles",
        headers=c1_h,
        json={"vehicle_type": "FOUR_WHEELER", "make": "Maruti", "model": "Swift", "registration_number": "KA01XY9999"},
    )
    assert v_resp.status_code == 201
    v_id = v_resp.get_json()["id"]

    # C2 cannot read C1's vehicle (404)
    assert client.get(f"/api/v1/vehicles/{v_id}", headers=c2_h).status_code == 404

    # C2 cannot create a breakdown request using C1's vehicle (404)
    bad_req = client.post(
        "/api/v1/requests",
        headers=c2_h,
        json={
            "vehicle_id": v_id,
            "category_id": cat_id,
            "pin_code": "560038",
            "locality": "Indiranagar",
            "landmark": "Near Metro",
            "description": "Flat rear tyre on main road",
        },
    )
    assert bad_req.status_code == 404


def test_idempotency_replay_and_conflict_on_request_creation(app, client):
    with app.app_context():
        cust = register_user(name="Idem", email="idem@example.com", phone="9000000003", password="Password123!")
        cat = ServiceCategory(name="Battery", description="Jumpstart", requires_quotation=False)
        db.session.add(cat)
        db.session.commit()
        h = _auth_header(cust)
        cat_id = cat.id

    v_id = client.post(
        "/api/v1/vehicles",
        headers=h,
        json={"vehicle_type": "TWO_WHEELER", "make": "TVS", "model": "Jupiter", "registration_number": "KA05CD4321"},
    ).get_json()["id"]

    payload = {
        "vehicle_id": v_id,
        "category_id": cat_id,
        "pin_code": "560038",
        "locality": "Indiranagar",
        "landmark": "100ft Road",
        "description": "Battery dead, needs jump start",
    }

    r1 = client.post("/api/v1/requests", headers={**h, "Idempotency-Key": "req-key-1"}, json=payload)
    assert r1.status_code == 201
    ref1 = r1.get_json()["reference_number"]

    # Exact replay -> same 201 and same reference_number, NO duplicate row
    r2 = client.post("/api/v1/requests", headers={**h, "Idempotency-Key": "req-key-1"}, json=payload)
    assert r2.status_code == 201
    assert r2.get_json()["reference_number"] == ref1
    with app.app_context():
        assert db.session.query(BreakdownRequest).count() == 1

    # Same key with different payload -> 409 IDEMPOTENCY_CONFLICT
    r3 = client.post(
        "/api/v1/requests",
        headers={**h, "Idempotency-Key": "req-key-1"},
        json={**payload, "description": "Different problem description"},
    )
    assert r3.status_code == 409
    assert r3.get_json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_photo_upload_validation_exif_strip_and_authorization(app, client):
    with app.app_context():
        c1 = register_user(name="Photo1", email="ph1@example.com", phone="9000000004", password="Password123!")
        c2 = register_user(name="Photo2", email="ph2@example.com", phone="9000000005", password="Password123!")
        cat = ServiceCategory(name="Mechanic", description="Repair", requires_quotation=True)
        db.session.add(cat)
        db.session.commit()
        h1 = _auth_header(c1)
        h2 = _auth_header(c2)
        cat_id = cat.id

    v_id = client.post(
        "/api/v1/vehicles",
        headers=h1,
        json={"vehicle_type": "FOUR_WHEELER", "make": "Hyundai", "model": "i20", "registration_number": "KA03EF1111"},
    ).get_json()["id"]

    # 1. Invalid non-image file disguised as .jpg -> rejected (422)
    bad = client.post(
        "/api/v1/requests",
        headers=h1,
        data={
            "vehicle_id": str(v_id),
            "category_id": str(cat_id),
            "pin_code": "560038",
            "locality": "Indiranagar",
            "landmark": "CMH Road",
            "description": "Engine warning light",
            "photo": (io.BytesIO(b"not-an-image-script"), "evil.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert bad.status_code == 422

    # 2. Valid JPEG with EXIF -> saved outside static/, EXIF stripped, only owner can read
    jpeg_with_exif = _make_jpeg_bytes(with_exif=True)
    ok = client.post(
        "/api/v1/requests",
        headers=h1,
        data={
            "vehicle_id": str(v_id),
            "category_id": str(cat_id),
            "pin_code": "560038",
            "locality": "Indiranagar",
            "landmark": "CMH Road",
            "description": "Coolant leak under hood",
            "photo": (io.BytesIO(jpeg_with_exif), "my_car.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert ok.status_code == 201
    req_id = ok.get_json()["id"]
    assert ok.get_json()["has_photo"] is True

    # Verify EXIF stripped on disk
    with app.app_context():
        req = db.session.get(BreakdownRequest, req_id)
        assert req is not None and req.photo_path is not None
        saved_path = Path(app.config["UPLOAD_FOLDER"]) / req.photo_path
        assert saved_path.is_file()
        with Image.open(saved_path) as saved_img:
            assert len(saved_img.getexif()) == 0

    # Owner can view photo (200); another customer gets 404
    assert client.get(f"/api/v1/requests/{req_id}/photo", headers=h1).status_code == 200
    assert client.get(f"/api/v1/requests/{req_id}/photo", headers=h2).status_code == 404
    assert client.get(f"/api/v1/requests/{req_id}", headers=h2).status_code == 404
