"""Thin /api/v1 JSON API blueprint."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request, send_file

from app.errors import AppError
from app.extensions import db, limiter
from app.models.audit import AuditLog
from app.models.provider import ProviderArea, ProviderDocument, ProviderProfile, ProviderService, ServiceCategory
from app.models.request import (
    BreakdownRequest,
    ProviderAttempt,
    Quotation,
    RequestStatusHistory,
    Review,
    Vehicle,
)
from app.services.provider_documents import decide_provider_document, save_provider_document
from app.models.user import User
from app.models.complaint import Complaint
from app.services.attempts import (
    accept_attempt,
    expire_overdue_attempts,
    reject_attempt,
    select_provider_for_request,
)
from app.services.auth_service import (
    authenticate_user,
    issue_token_pair,
    register_user,
    revoke_refresh_session,
    rotate_refresh_session,
)
from app.services.authz import get_current_user, require_auth, require_role
from app.services.audit import log_audit
from app.services.admin_analytics import get_request_analytics
from app.services.availability import set_provider_availability
from app.services.demo_providers import DEMO_DISCLAIMER
from app.services.matching import (
    find_hybrid_providers,
    find_matching_providers_for_request,
)
from app.services.quotations import decide_quotation, submit_quotation
from app.services.passwords import (
    build_password_reset_link,
    change_password,
    request_password_reset,
    reset_password,
)
from app.services.reviews import submit_review
from app.services.status_machine import transition_request_status, withdraw_assignment
from app.services.providers import (
    create_category,
    create_provider_profile,
    deactivate_provider_area,
    deactivate_provider_service,
    decide_provider_verification,
    get_provider_by_user_id,
    paginate_query,
    update_category,
    update_provider_profile,
    upsert_provider_area,
    upsert_provider_service,
)
from app.services.requests_service import (
    create_breakdown_request,
    create_vehicle,
    deactivate_vehicle,
    get_authorized_request,
    get_or_create_customer_profile,
    get_owned_vehicle,
    update_customer_profile,
    update_vehicle,
)
from app.services.uploads import resolve_photo_path
from app.services.validators import (
    validate_breakdown_request_payload,
    validate_category_payload,
    validate_login_payload,
    validate_new_password,
    validate_provider_area_payload,
    validate_provider_profile_payload,
    validate_provider_service_payload,
    validate_register_payload,
    validate_vehicle_payload,
)

api_v1_bp = Blueprint("api_v1", __name__)


def _page_args() -> tuple[int, int]:
    page = request.args.get("page", default=1, type=int) or 1
    per_page = request.args.get("per_page", default=20, type=int) or 20
    return page, per_page


@api_v1_bp.get("/health")
def api_health():
    """API v1 health check endpoint."""
    return jsonify({"status": "ok", "service": "roadresq-api", "version": "v1"}), 200


# ---------------------------------------------------------------------------
# Auth (Stage 1)
# ---------------------------------------------------------------------------


@api_v1_bp.post("/auth/register")
def auth_register():
    payload = validate_register_payload(request.get_json(silent=True))
    user = register_user(**payload)
    return jsonify(issue_token_pair(user)), 201


@api_v1_bp.post("/auth/login")
@limiter.limit(lambda: current_app.config["LOGIN_RATE_LIMIT"])
def auth_login():
    payload = validate_login_payload(request.get_json(silent=True))
    user = authenticate_user(payload["email"], payload["password"])
    return jsonify(issue_token_pair(user)), 200


@api_v1_bp.post("/auth/forgot-password")
@limiter.limit("5 per hour")
def auth_forgot_password():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not str(data.get("email") or "").strip():
        raise AppError("VALIDATION_ERROR", "A valid email address is required.", 422)
    request_password_reset(
        str(data["email"]),
        build_password_reset_link,
    )
    return jsonify({"message": "If an active account uses that email, a reset link has been sent."}), 200


@api_v1_bp.post("/auth/reset-password")
@limiter.limit("10 per hour")
def auth_reset_password():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    token = str(data.get("token") or "").strip()
    if not token:
        raise AppError("INVALID_RESET_TOKEN", "A password reset token is required.", 400)
    password = validate_new_password(data.get("new_password"))
    reset_password(token=token, new_password=password)
    return jsonify({"message": "Password reset successfully. Sign in again."}), 200


@api_v1_bp.post("/auth/change-password")
@require_auth
def auth_change_password():
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    current_password = str(data.get("current_password") or "")
    new_password = validate_new_password(data.get("new_password"))
    change_password(user=user, current_password=current_password, new_password=new_password)
    return jsonify({"message": "Password changed. Sign in again on your other devices."}), 200


@api_v1_bp.post("/auth/refresh")
def auth_refresh():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not str(data.get("refresh_token") or "").strip():
        raise AppError(
            "VALIDATION_ERROR",
            "Refresh token is required.",
            422,
            {"refresh_token": ["Refresh token is required."]},
        )
    return jsonify(rotate_refresh_session(str(data["refresh_token"]).strip())), 200


@api_v1_bp.post("/auth/logout")
def auth_logout():
    data = request.get_json(silent=True) or {}
    if isinstance(data, dict) and data.get("refresh_token"):
        revoke_refresh_session(str(data["refresh_token"]).strip())
    return jsonify({"message": "Logged out successfully."}), 200


@api_v1_bp.get("/auth/me")
@require_auth
def auth_me():
    user = get_current_user()
    assert user is not None
    return jsonify(user.to_dict()), 200


# ---------------------------------------------------------------------------
# Categories (Stage 2)
# ---------------------------------------------------------------------------


@api_v1_bp.get("/categories")
def list_categories():
    page, per_page = _page_args()
    query = (
        db.session.query(ServiceCategory)
        .filter(ServiceCategory.is_active.is_(True))
        .order_by(ServiceCategory.id.asc())
    )
    items, meta = paginate_query(query, page, per_page)
    return jsonify({"items": [c.to_dict() for c in items], "pagination": meta}), 200


# ---------------------------------------------------------------------------
# Providers (Stage 2)
# ---------------------------------------------------------------------------


@api_v1_bp.post("/providers/register")
@require_role("PROVIDER")
def register_provider_profile():
    user = get_current_user()
    assert user is not None
    payload = validate_provider_profile_payload(request.get_json(silent=True))
    profile = create_provider_profile(user_id=user.id, **payload)
    return jsonify(profile.to_dict()), 201


@api_v1_bp.get("/providers/me")
@require_role("PROVIDER")
def get_my_provider_profile():
    user = get_current_user()
    assert user is not None
    return jsonify(get_provider_by_user_id(user.id).to_dict()), 200


@api_v1_bp.put("/providers/me")
@require_role("PROVIDER")
def update_my_provider_profile():
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    payload = validate_provider_profile_payload(request.get_json(silent=True))
    updated = update_provider_profile(profile, **payload)
    return jsonify(updated.to_dict()), 200


@api_v1_bp.put("/providers/me/availability")
@require_role("PROVIDER")
def update_my_availability():
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    updated = set_provider_availability(profile, str(data.get("availability_status") or ""))
    return jsonify(updated.to_dict()), 200


@api_v1_bp.get("/providers/me/services")
@require_role("PROVIDER")
def list_my_services():
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    services = (
        db.session.query(ProviderService)
        .filter(ProviderService.provider_id == profile.id, ProviderService.is_active.is_(True))
        .all()
    )
    return jsonify({"items": [s.to_dict() for s in services]}), 200


@api_v1_bp.post("/providers/me/services")
@require_role("PROVIDER")
def add_my_service():
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    payload = validate_provider_service_payload(request.get_json(silent=True))
    service = upsert_provider_service(profile, **payload)
    return jsonify(service.to_dict()), 201


@api_v1_bp.delete("/providers/me/services/<int:service_id>")
@require_role("PROVIDER")
def delete_my_service(service_id: int):
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    deactivate_provider_service(profile, service_id)
    return jsonify({"message": "Service deactivated."}), 200


@api_v1_bp.get("/providers/me/areas")
@require_role("PROVIDER")
def list_my_areas():
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    areas = (
        db.session.query(ProviderArea)
        .filter(ProviderArea.provider_id == profile.id, ProviderArea.is_active.is_(True))
        .all()
    )
    return jsonify({"items": [a.to_dict() for a in areas]}), 200


@api_v1_bp.post("/providers/me/areas")
@require_role("PROVIDER")
def add_my_area():
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    payload = validate_provider_area_payload(request.get_json(silent=True))
    area = upsert_provider_area(profile, **payload)
    return jsonify(area.to_dict()), 201


@api_v1_bp.delete("/providers/me/areas/<int:area_id>")
@require_role("PROVIDER")
def delete_my_area(area_id: int):
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    deactivate_provider_area(profile, area_id)
    return jsonify({"message": "Area deactivated."}), 200


@api_v1_bp.get("/providers/me/documents")
@require_role("PROVIDER")
def list_my_provider_documents():
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    rows = (
        db.session.query(ProviderDocument)
        .filter(ProviderDocument.provider_id == profile.id)
        .order_by(ProviderDocument.document_type.asc())
        .all()
    )
    return jsonify({"items": [row.to_dict() for row in rows]}), 200


@api_v1_bp.post("/providers/me/documents")
@require_role("PROVIDER")
def upload_provider_document():
    user = get_current_user()
    assert user is not None
    profile = get_provider_by_user_id(user.id)
    upload = request.files.get("document")
    if upload is None:
        raise AppError("VALIDATION_ERROR", "Select a verification document.", 422)
    document = save_provider_document(
        provider=profile,
        document_type=request.form.get("document_type", ""),
        upload=upload,
    )
    return jsonify(document.to_dict()), 201


# ---------------------------------------------------------------------------
# Admin (Stage 2)
# ---------------------------------------------------------------------------


@api_v1_bp.get("/admin/providers/pending")
@require_role("ADMIN")
def admin_pending_providers():
    page, per_page = _page_args()
    query = (
        db.session.query(ProviderProfile)
        .filter(ProviderProfile.verification_status == "PENDING_VERIFICATION")
        .order_by(ProviderProfile.created_at.asc())
    )
    items, meta = paginate_query(query, page, per_page)
    return jsonify({"items": [p.to_dict() for p in items], "pagination": meta}), 200


@api_v1_bp.post("/admin/providers/<int:provider_id>/decision")
@require_role("ADMIN")
def admin_decide_provider(provider_id: int):
    admin = get_current_user()
    assert admin is not None
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    updated = decide_provider_verification(
        admin_user_id=admin.id,
        provider_id=provider_id,
        decision=str(data.get("decision") or ""),
        note=data.get("note"),
    )
    return jsonify(updated.to_dict()), 200


@api_v1_bp.post("/admin/provider-documents/<int:document_id>/decision")
@require_role("ADMIN")
def admin_decide_provider_document(document_id: int):
    admin = get_current_user()
    assert admin is not None
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    document = decide_provider_document(
        admin_user_id=admin.id,
        document_id=document_id,
        decision=str(data.get("decision") or ""),
        note=data.get("note"),
    )
    return jsonify(document.to_dict()), 200


@api_v1_bp.get("/admin/provider-documents/<int:document_id>/file")
@require_role("ADMIN")
def admin_download_provider_document(document_id: int):
    from pathlib import Path

    document = db.session.get(ProviderDocument, document_id)
    if document is None:
        raise AppError("NOT_FOUND", "Provider document not found.", 404)
    directory = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    path = (directory / document.stored_filename).resolve()
    if path.parent != directory or not path.is_file():
        raise AppError("NOT_FOUND", "Provider document not found.", 404)
    return send_file(path, as_attachment=True, download_name=document.original_filename)


@api_v1_bp.get("/admin/categories")
@require_role("ADMIN")
def admin_list_categories():
    page, per_page = _page_args()
    query = db.session.query(ServiceCategory).order_by(ServiceCategory.id.asc())
    items, meta = paginate_query(query, page, per_page)
    return jsonify({"items": [c.to_dict() for c in items], "pagination": meta}), 200


@api_v1_bp.post("/admin/categories")
@require_role("ADMIN")
def admin_create_category():
    admin = get_current_user()
    assert admin is not None
    payload = validate_category_payload(request.get_json(silent=True))
    cat = create_category(admin_user_id=admin.id, **payload)
    return jsonify(cat.to_dict()), 201


@api_v1_bp.patch("/admin/categories/<int:category_id>")
@require_role("ADMIN")
def admin_update_category(category_id: int):
    admin = get_current_user()
    assert admin is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    cat = update_category(
        admin_user_id=admin.id,
        category_id=category_id,
        description=data.get("description"),
        requires_quotation=data.get("requires_quotation"),
        is_active=data.get("is_active"),
    )
    return jsonify(cat.to_dict()), 200


@api_v1_bp.get("/admin/audit")
@require_role("ADMIN")
def admin_list_audit():
    page, per_page = _page_args()
    query = db.session.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    items, meta = paginate_query(query, page, per_page)
    return jsonify({"items": [a.to_dict() for a in items], "pagination": meta}), 200


@api_v1_bp.get("/admin/analytics")
@require_role("ADMIN")
def admin_request_analytics():
    return jsonify(get_request_analytics()), 200


@api_v1_bp.post("/admin/requests/<int:request_id>/reassign")
@require_role("ADMIN")
def admin_reassign_request(request_id: int):
    admin = get_current_user()
    assert admin is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    try:
        provider_id = int(data.get("provider_id"))
    except (TypeError, ValueError) as exc:
        raise AppError("VALIDATION_ERROR", "A valid provider_id is required.", 422) from exc
    note = str(data.get("note") or "").strip()
    req = db.session.get(BreakdownRequest, request_id)
    if req is None:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)
    if req.status in {"ACCEPTED", "ON_THE_WAY"}:
        withdraw_assignment(actor=admin, request_id=req.id, note=note)
    req = db.session.get(BreakdownRequest, request_id)
    assert req is not None
    status_code, body = select_provider_for_request(
        customer=admin,
        request_id=req.id,
        provider_id=provider_id,
        idempotency_key=request.headers.get("Idempotency-Key"),
    )
    log_audit(
        actor_user_id=admin.id,
        action="ADMIN_PROVIDER_REASSIGN",
        entity_type="BreakdownRequest",
        entity_id=req.id,
        metadata={"provider_id": provider_id, "reason": note},
    )
    return jsonify(body), status_code


# ---------------------------------------------------------------------------
# Customer Profile, Vehicles, Requests & Photos (Stage 3)
# ---------------------------------------------------------------------------


@api_v1_bp.get("/me")
@require_auth
def get_my_profile():
    user = get_current_user()
    assert user is not None
    prof = get_or_create_customer_profile(user.id)
    return jsonify({"user": user.to_dict(), "preferred_area": prof.preferred_area, "emergency_contact": prof.emergency_contact}), 200


@api_v1_bp.put("/me")
@require_auth
def update_my_profile():
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    updated_user, prof = update_customer_profile(
        user,
        name=data.get("name"),
        phone=data.get("phone"),
        preferred_area=data.get("preferred_area"),
        emergency_contact=data.get("emergency_contact"),
    )
    return jsonify({"user": updated_user.to_dict(), "preferred_area": prof.preferred_area, "emergency_contact": prof.emergency_contact}), 200


@api_v1_bp.get("/vehicles")
@require_role("CUSTOMER")
def list_my_vehicles():
    user = get_current_user()
    assert user is not None
    page, per_page = _page_args()
    query = (
        db.session.query(Vehicle)
        .filter(Vehicle.customer_id == user.id, Vehicle.is_active.is_(True))
        .order_by(Vehicle.id.desc())
    )
    items, meta = paginate_query(query, page, per_page)
    return jsonify({"items": [v.to_dict() for v in items], "pagination": meta}), 200


@api_v1_bp.post("/vehicles")
@require_role("CUSTOMER")
def add_vehicle():
    user = get_current_user()
    assert user is not None
    payload = validate_vehicle_payload(request.get_json(silent=True))
    vehicle = create_vehicle(customer_id=user.id, **payload)
    return jsonify(vehicle.to_dict()), 201


@api_v1_bp.get("/vehicles/<int:vehicle_id>")
@require_role("CUSTOMER")
def get_vehicle_detail(vehicle_id: int):
    user = get_current_user()
    assert user is not None
    vehicle = get_owned_vehicle(vehicle_id, user)
    return jsonify(vehicle.to_dict()), 200


@api_v1_bp.put("/vehicles/<int:vehicle_id>")
@require_role("CUSTOMER")
def edit_vehicle(vehicle_id: int):
    user = get_current_user()
    assert user is not None
    vehicle = get_owned_vehicle(vehicle_id, user)
    payload = validate_vehicle_payload(request.get_json(silent=True))
    updated = update_vehicle(vehicle, **payload)
    return jsonify(updated.to_dict()), 200


@api_v1_bp.delete("/vehicles/<int:vehicle_id>")
@require_role("CUSTOMER")
def remove_vehicle(vehicle_id: int):
    user = get_current_user()
    assert user is not None
    vehicle = get_owned_vehicle(vehicle_id, user)
    deactivate_vehicle(vehicle)
    return jsonify({"message": "Vehicle deactivated."}), 200


@api_v1_bp.get("/requests")
@require_role("CUSTOMER")
def list_my_requests():
    user = get_current_user()
    assert user is not None
    page, per_page = _page_args()
    query = (
        db.session.query(BreakdownRequest)
        .filter(BreakdownRequest.customer_id == user.id)
        .order_by(BreakdownRequest.created_at.desc(), BreakdownRequest.id.desc())
    )
    items, meta = paginate_query(query, page, per_page)
    return jsonify({"items": [r.to_dict() for r in items], "pagination": meta}), 200


@api_v1_bp.post("/requests")
@require_role("CUSTOMER")
def create_request_endpoint():
    user = get_current_user()
    assert user is not None
    if request.content_type and "multipart/form-data" in request.content_type:
        raw_data = request.form.to_dict()
        photo = request.files.get("photo")
    else:
        raw_data = request.get_json(silent=True)
        photo = None

    payload = validate_breakdown_request_payload(raw_data)
    idem_key = request.headers.get("Idempotency-Key")
    status_code, body = create_breakdown_request(
        customer=user,
        photo_file=photo,
        idempotency_key=idem_key,
        **payload,
    )
    return jsonify(body), status_code


@api_v1_bp.get("/requests/<int:request_id>")
@require_auth
def get_request_detail(request_id: int):
    user = get_current_user()
    assert user is not None
    expire_overdue_attempts(request_id=request_id)
    req = get_authorized_request(request_id, user)
    result = req.to_dict()
    if user.role == "CUSTOMER" and req.customer_id == user.id and req.assigned_provider_id is not None \
            and req.status in {"ACCEPTED", "ON_THE_WAY", "WORK_STARTED", "COMPLETED"}:
        profile = db.session.get(ProviderProfile, req.assigned_provider_id)
        provider_user = db.session.get(User, profile.user_id) if profile is not None else None
        if profile is not None and provider_user is not None:
            result["assigned_provider"] = {
                "business_name": profile.business_name,
                "phone": provider_user.phone,
            }
    elif user.role == "PROVIDER" and req.assigned_provider_id is not None \
            and req.status in {"ACCEPTED", "ON_THE_WAY", "WORK_STARTED", "COMPLETED"}:
        profile = db.session.get(ProviderProfile, req.assigned_provider_id)
        if profile is not None and profile.user_id == user.id:
            customer = db.session.get(User, req.customer_id)
            if customer is not None:
                result["customer_contact"] = {"name": customer.name, "phone": customer.phone}
    return jsonify(result), 200


@api_v1_bp.get("/requests/<int:request_id>/updates")
@require_auth
def get_request_updates(request_id: int):
    user = get_current_user()
    assert user is not None
    expire_overdue_attempts(request_id=request_id)
    req = get_authorized_request(request_id, user)
    attempts = (
        db.session.query(ProviderAttempt)
        .filter(ProviderAttempt.request_id == req.id)
        .order_by(ProviderAttempt.id.asc())
        .all()
    )
    quotations = (
        db.session.query(Quotation)
        .filter(Quotation.request_id == req.id)
        .order_by(Quotation.id.asc())
        .all()
    )
    return jsonify({
        "request": req.to_dict(),
        "attempts": [
            {
                "id": item.id,
                "provider_id": item.provider_id,
                "outcome": item.outcome,
                "updated_at": item.updated_at.isoformat() if item.updated_at else None,
            }
            for item in attempts
        ],
        "quotations": [
            {
                "id": item.id,
                "version": item.version,
                "status": item.status,
                "updated_at": item.decided_at.isoformat() if item.decided_at else item.created_at.isoformat(),
            }
            for item in quotations
        ],
    }), 200


@api_v1_bp.get("/requests/<int:request_id>/photo")
@require_auth
def get_request_photo(request_id: int):
    user = get_current_user()
    assert user is not None
    req = get_authorized_request(request_id, user)
    if not req.photo_path:
        raise AppError("NOT_FOUND", "Photo not found.", 404)
    path = resolve_photo_path(req.photo_path)
    return send_file(path)


# ---------------------------------------------------------------------------
# Matching, Provider Selection & Accept/Reject (Stage 4)
# ---------------------------------------------------------------------------


@api_v1_bp.get("/providers/match-preview")
@require_role("CUSTOMER")
def preview_matching_providers():
    raw_cat = request.args.get("category_id")
    pin_code = (request.args.get("pin_code") or "").strip()
    locality = (request.args.get("locality") or "").strip()
    landmark = (request.args.get("landmark") or "").strip()
    try:
        category_id = int(raw_cat)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise AppError(
            "VALIDATION_ERROR",
            "Valid category_id is required.",
            422,
            {"category_id": ["Valid category_id is required."]},
        ) from exc
    if len(pin_code) != 6 or not pin_code.isdigit():
        raise AppError(
            "VALIDATION_ERROR",
            "PIN code must be a valid 6-digit number.",
            422,
            {"pin_code": ["PIN code must be a valid 6-digit number."]},
        )
    matches, used_demo = find_hybrid_providers(
        category_id=category_id,
        pin_code=pin_code,
        locality=locality,
        landmark=landmark,
    )
    if used_demo:
        msg = f"Demo Mode: showing {len(matches)} sample mechanic shop(s) for {locality or f'PIN {pin_code}'}."
    elif matches:
        msg = f"Found {len(matches)} verified provider(s) for PIN {pin_code}."
    else:
        msg = f"No verified providers currently match this service in PIN {pin_code}. You can still submit your request and check back shortly."
    return jsonify({
        "items": matches,
        "is_demo_mode": used_demo,
        "disclaimer": DEMO_DISCLAIMER if used_demo else None,
        "message": msg,
    }), 200


@api_v1_bp.get("/requests/<int:request_id>/matches")
@require_role("CUSTOMER")
def get_request_matches(request_id: int):
    user = get_current_user()
    assert user is not None
    expire_overdue_attempts(request_id=request_id)
    req = get_authorized_request(request_id, user)
    if req.status != "PENDING":
        return jsonify({"items": [], "is_demo_mode": False, "disclaimer": None, "message": "Matching is only available while request is PENDING."}), 200
    matches, used_demo = find_matching_providers_for_request(req)
    if used_demo:
        msg = f"Demo Mode: showing {len(matches)} sample mechanic shop(s) for {req.locality} ({req.pin_code})."
    elif matches:
        msg = f"Found {len(matches)} eligible provider(s). Prices shown are estimates."
    else:
        msg = "No verified providers currently match this service and PIN code. Try again shortly."
    return jsonify({
        "items": matches,
        "is_demo_mode": used_demo,
        "disclaimer": DEMO_DISCLAIMER if used_demo else None,
        "message": msg,
    }), 200


@api_v1_bp.post("/requests/<int:request_id>/select-provider")
@require_role("CUSTOMER")
def select_provider_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    try:
        provider_id = int(data.get("provider_id"))  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise AppError(
            "VALIDATION_ERROR",
            "Valid provider_id is required.",
            422,
            {"provider_id": ["Valid provider_id is required."]},
        ) from exc

    idem_key = request.headers.get("Idempotency-Key")
    status_code, body = select_provider_for_request(
        customer=user,
        request_id=request_id,
        provider_id=provider_id,
        idempotency_key=idem_key,
    )
    return jsonify(body), status_code


@api_v1_bp.get("/provider/requests")
@require_role("PROVIDER")
def list_provider_requests():
    user = get_current_user()
    assert user is not None
    provider = get_provider_by_user_id(user.id)
    expire_overdue_attempts(provider_id=provider.id)
    page, per_page = _page_args()
    query = (
        db.session.query(ProviderAttempt)
        .filter(ProviderAttempt.provider_id == provider.id)
        .order_by(ProviderAttempt.offered_at.desc())
    )
    items, meta = paginate_query(query, page, per_page)
    serialized = []
    for att in items:
        req = db.session.get(BreakdownRequest, att.request_id)
        if req is None:
            continue
        req_dict = req.to_dict()
        # Privacy: only reveal customer name & phone after provider acceptance
        if att.outcome == "ACCEPTED" and req.status in {"ACCEPTED", "ON_THE_WAY", "WORK_STARTED", "COMPLETED"}:
            cust = db.session.get(User, req.customer_id)
            if cust is not None:
                req_dict["customer_contact"] = {"name": cust.name, "phone": cust.phone}
        serialized.append({"request": req_dict, "attempt": att.to_dict()})
    return (
        jsonify(
            {
                "items": serialized,
                "pagination": meta,
            }
        ),
        200,
    )


@api_v1_bp.post("/provider/requests/<int:request_id>/accept")
@require_role("PROVIDER")
def accept_provider_request(request_id: int):
    user = get_current_user()
    assert user is not None
    req = accept_attempt(provider_user=user, request_id=request_id)
    return jsonify(req.to_dict()), 200


@api_v1_bp.post("/provider/requests/<int:request_id>/reject")
@require_role("PROVIDER")
def reject_provider_request(request_id: int):
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    attempt = reject_attempt(
        provider_user=user,
        request_id=request_id,
        reason=str(data.get("reason") or ""),
    )
    return jsonify(attempt.to_dict()), 200


# ---------------------------------------------------------------------------
# Quotations, StatusMachine, History, Summary, Reviews & Admin Monitor (Stage 5)
# ---------------------------------------------------------------------------


@api_v1_bp.post("/provider/requests/<int:request_id>/quotation")
@require_role("PROVIDER")
def submit_quotation_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    try:
        amount = int(data.get("amount"))  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise AppError(
            "VALIDATION_ERROR",
            "Amount must be an integer in paise.",
            422,
            {"amount": ["Amount must be an integer in paise."]},
        ) from exc

    status_code, body = submit_quotation(
        provider_user=user,
        request_id=request_id,
        amount=amount,
        notes=data.get("notes"),
        idempotency_key=request.headers.get("Idempotency-Key"),
    )
    return jsonify(body), status_code


@api_v1_bp.get("/requests/<int:request_id>/quotations")
@require_auth
def list_quotations_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    req = get_authorized_request(request_id, user)
    quotations = (
        db.session.query(Quotation)
        .filter(Quotation.request_id == req.id)
        .order_by(Quotation.version.desc())
        .all()
    )
    return jsonify({"items": [q.to_dict() for q in quotations]}), 200


@api_v1_bp.post("/requests/<int:request_id>/quotation/decision")
@require_role("CUSTOMER")
def decide_quotation_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    status_code, body = decide_quotation(
        customer=user,
        request_id=request_id,
        decision=str(data.get("decision") or ""),
        idempotency_key=request.headers.get("Idempotency-Key"),
    )
    return jsonify(body), status_code


@api_v1_bp.post("/provider/requests/<int:request_id>/status")
@require_role("PROVIDER")
def update_status_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    target_status = str(data.get("status") or "")
    if target_status.strip().upper() == "CANCELLED":
        status_code, body = withdraw_assignment(
            actor=user,
            request_id=request_id,
            note=str(data.get("note") or ""),
        )
        return jsonify(body), status_code
    status_code, body = transition_request_status(
        actor=user,
        request_id=request_id,
        target_status=target_status,
        note=data.get("note"),
        idempotency_key=request.headers.get("Idempotency-Key"),
    )
    return jsonify(body), status_code


@api_v1_bp.post("/requests/<int:request_id>/cancel")
@require_auth
def cancel_request_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True) or {}
    note = data.get("note") if isinstance(data, dict) else None
    if user.role == "PROVIDER":
        status_code, body = withdraw_assignment(
            actor=user,
            request_id=request_id,
            note=str(note or ""),
        )
    else:
        status_code, body = transition_request_status(
            actor=user,
            request_id=request_id,
            target_status="CANCELLED",
            note=note,
            idempotency_key=request.headers.get("Idempotency-Key"),
        )
    return jsonify(body), status_code


@api_v1_bp.post("/requests/<int:request_id>/switch-provider")
@require_role("CUSTOMER")
def switch_provider_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    status_code, body = withdraw_assignment(
        actor=user,
        request_id=request_id,
        note=str(data.get("note") or ""),
    )
    return jsonify(body), status_code


@api_v1_bp.post("/requests/<int:request_id>/complaints")
@require_role("CUSTOMER", "PROVIDER")
def create_complaint_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    get_authorized_request(request_id, user)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    subject = str(data.get("subject") or "").strip()
    description = str(data.get("description") or "").strip()
    if len(subject) < 3 or len(subject) > 120 or len(description) < 10 or len(description) > 4000:
        raise AppError(
            "VALIDATION_ERROR",
            "Enter a subject and a description between 10 and 4000 characters.",
            422,
        )
    complaint = Complaint(
        request_id=request_id,
        reporter_user_id=user.id,
        subject=subject,
        description=description,
        status="OPEN",
    )
    db.session.add(complaint)
    db.session.commit()
    return jsonify(complaint.to_dict()), 201


@api_v1_bp.get("/admin/complaints")
@require_role("ADMIN")
def list_admin_complaints():
    page, per_page = _page_args()
    query = db.session.query(Complaint).order_by(Complaint.created_at.desc(), Complaint.id.desc())
    items, meta = paginate_query(query, page, per_page)
    return jsonify({"items": [item.to_dict() for item in items], "pagination": meta}), 200


@api_v1_bp.patch("/admin/complaints/<int:complaint_id>")
@require_role("ADMIN")
def update_admin_complaint(complaint_id: int):
    admin = get_current_user()
    assert admin is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        raise AppError("NOT_FOUND", "Complaint not found.", 404)
    status = str(data.get("status") or "").upper()
    if status not in {"OPEN", "IN_REVIEW", "RESOLVED"}:
        raise AppError("VALIDATION_ERROR", "Select OPEN, IN_REVIEW, or RESOLVED.", 422)
    note = str(data.get("admin_note") or "").strip()
    if len(note) > 4000:
        raise AppError("VALIDATION_ERROR", "Admin note must be at most 4000 characters.", 422)
    complaint.status = status
    complaint.admin_note = note or None
    complaint.resolved_by_user_id = admin.id if status == "RESOLVED" else None
    from app.services.notifications import create_notification

    create_notification(
        user_id=complaint.reporter_user_id,
        event_type="COMPLAINT_UPDATED",
        title="Complaint Status Updated",
        message=f"Your complaint ({complaint.subject}) is now {status}.",
        entity_type="Complaint",
        entity_id=complaint.id,
        commit=False,
    )
    db.session.commit()
    return jsonify(complaint.to_dict()), 200


@api_v1_bp.get("/requests/<int:request_id>/history")
@require_auth
def request_history_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    req = get_authorized_request(request_id, user)
    history = (
        db.session.query(RequestStatusHistory)
        .filter(RequestStatusHistory.request_id == req.id)
        .order_by(RequestStatusHistory.created_at.asc(), RequestStatusHistory.id.asc())
        .all()
    )
    return jsonify({"items": [h.to_dict() for h in history]}), 200


@api_v1_bp.get("/requests/<int:request_id>/summary")
@require_auth
def request_summary_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    req = get_authorized_request(request_id, user)
    accepted_q = (
        db.session.query(Quotation)
        .filter(Quotation.request_id == req.id, Quotation.status == "ACCEPTED")
        .first()
    )
    review = db.session.query(Review).filter(Review.request_id == req.id).first()
    history = (
        db.session.query(RequestStatusHistory)
        .filter(RequestStatusHistory.request_id == req.id)
        .order_by(RequestStatusHistory.created_at.asc(), RequestStatusHistory.id.asc())
        .all()
    )
    return (
        jsonify(
            {
                "request": req.to_dict(),
                "accepted_quotation": accepted_q.to_dict() if accepted_q else None,
                "review": review.to_dict() if review else None,
                "history": [h.to_dict() for h in history],
            }
        ),
        200,
    )


@api_v1_bp.post("/requests/<int:request_id>/review")
@require_role("CUSTOMER")
def submit_review_endpoint(request_id: int):
    user = get_current_user()
    assert user is not None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("BAD_REQUEST", "Request body must be JSON.", 400)
    try:
        rating = int(data.get("rating"))  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise AppError(
            "VALIDATION_ERROR",
            "Rating must be an integer between 1 and 5.",
            422,
            {"rating": ["Rating must be between 1 and 5."]},
        ) from exc

    status_code, body = submit_review(
        customer=user,
        request_id=request_id,
        rating=rating,
        comment=data.get("comment"),
        idempotency_key=request.headers.get("Idempotency-Key"),
    )
    return jsonify(body), status_code


@api_v1_bp.get("/admin/dashboard")
@require_role("ADMIN")
def admin_dashboard_endpoint():
    return (
        jsonify(
            {
                "total_users": db.session.query(User.id).count(),
                "pending_providers": db.session.query(ProviderProfile.id)
                .filter(ProviderProfile.verification_status == "PENDING_VERIFICATION")
                .count(),
                "approved_providers": db.session.query(ProviderProfile.id)
                .filter(ProviderProfile.verification_status == "APPROVED")
                .count(),
                "total_requests": db.session.query(BreakdownRequest.id).count(),
                "active_requests": db.session.query(BreakdownRequest.id)
                .filter(
                    BreakdownRequest.status.in_(
                        ["PENDING", "ACCEPTED", "ON_THE_WAY", "WORK_STARTED"]
                    )
                )
                .count(),
                "completed_requests": db.session.query(BreakdownRequest.id)
                .filter(BreakdownRequest.status == "COMPLETED")
                .count(),
            }
        ),
        200,
    )


@api_v1_bp.get("/admin/requests")
@require_role("ADMIN")
def admin_requests_endpoint():
    page, per_page = _page_args()
    query = db.session.query(BreakdownRequest).order_by(
        BreakdownRequest.created_at.desc(), BreakdownRequest.id.desc()
    )
    items, meta = paginate_query(query, page, per_page)
    return jsonify({"items": [r.to_dict() for r in items], "pagination": meta}), 200


@api_v1_bp.get("/admin/users")
@require_role("ADMIN")
def admin_list_users_endpoint():
    page, per_page = _page_args()
    q = (request.args.get("q") or "").strip()
    role = (request.args.get("role") or "").strip().upper()
    query = db.session.query(User)
    if role in {"CUSTOMER", "PROVIDER", "ADMIN"}:
        query = query.filter(User.role == role)
    if q:
        query = query.filter((User.name.ilike(f"%{q}%")) | (User.email.ilike(f"%{q}%")))
    items, meta = paginate_query(query.order_by(User.id.desc()), page, per_page)
    return jsonify({"items": [u.to_dict() for u in items], "pagination": meta}), 200


@api_v1_bp.get("/admin/providers")
@require_role("ADMIN")
def admin_list_providers_endpoint():
    page, per_page = _page_args()
    q = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or request.args.get("verification_status") or "").strip().upper()
    query = db.session.query(ProviderProfile)
    if status in {"PENDING_VERIFICATION", "APPROVED", "REJECTED", "SUSPENDED"}:
        query = query.filter(ProviderProfile.verification_status == status)
    if q:
        query = query.filter(ProviderProfile.business_name.ilike(f"%{q}%"))
    items, meta = paginate_query(query.order_by(ProviderProfile.id.desc()), page, per_page)
    return jsonify({"items": [p.to_dict() for p in items], "pagination": meta}), 200


# ---------------------------------------------------------------------------
# In-App Notifications (Stage U6)
# ---------------------------------------------------------------------------


@api_v1_bp.get("/notifications")
@require_auth
def list_notifications_endpoint():
    from app.models.notification import Notification

    user = get_current_user()
    assert user is not None
    page, per_page = _page_args()
    query = (
        db.session.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    items, meta = paginate_query(query, page, per_page)
    return jsonify({"items": [n.to_dict() for n in items], "pagination": meta}), 200


@api_v1_bp.get("/notifications/unread-count")
@require_auth
def unread_notifications_count_endpoint():
    from app.services.notifications import get_unread_count

    user = get_current_user()
    assert user is not None
    return jsonify({"unread_count": get_unread_count(user.id)}), 200


@api_v1_bp.post("/notifications/<int:notification_id>/read")
@require_auth
def mark_notification_read_endpoint(notification_id: int):
    from app.services.notifications import mark_one_read

    user = get_current_user()
    assert user is not None
    notif = mark_one_read(user.id, notification_id)
    return jsonify(notif.to_dict()), 200


@api_v1_bp.post("/notifications/read-all")
@require_auth
def mark_all_notifications_read_endpoint():
    from app.services.notifications import mark_all_read

    user = get_current_user()
    assert user is not None
    count = mark_all_read(user.id)
    return jsonify({"message": f"Marked {count} notification(s) as read."}), 200
