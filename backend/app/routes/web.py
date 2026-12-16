"""Thin web routes blueprint: public pages, session auth, and Stage 2 provider/admin pages."""

from __future__ import annotations

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from sqlalchemy import func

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
from app.models.user import User
from app.models.complaint import Complaint
from app.services.attempts import (
    accept_attempt,
    expire_overdue_attempts,
    reject_attempt,
    select_provider_for_request,
)
from app.services.auth_service import authenticate_user, register_user
from app.services.authz import get_current_user, require_auth, require_role
from app.services.admin_analytics import get_request_analytics
from app.services.provider_documents import decide_provider_document, save_provider_document
from app.services.passwords import (
    build_password_reset_link,
    change_password,
    request_password_reset,
    reset_password,
)
from app.services.availability import set_provider_availability
from app.services.demo_providers import DEMO_DISCLAIMER
from app.services.matching import find_matching_providers, find_matching_providers_for_request
from app.services.quotations import decide_quotation, submit_quotation
from app.services.reviews import submit_review
from app.services.status_machine import transition_request_status, withdraw_assignment
from app.services.providers import (
    create_category,
    create_provider_profile,
    deactivate_provider_area,
    deactivate_provider_service,
    decide_provider_verification,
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

web_bp = Blueprint("web", __name__)

_ROLE_HOME = {
    "CUSTOMER": "web.customer_dashboard",
    "PROVIDER": "web.provider_dashboard",
    "ADMIN": "web.admin_dashboard",
}


def _redirect_for_role(role: str):
    return redirect(url_for(_ROLE_HOME.get(role, "web.index")))


@web_bp.get("/offline")
def offline_page():
    return render_template("offline.html")


@web_bp.get("/sw.js")
def service_worker():
    resp = current_app.send_static_file("sw.js")
    resp.headers["Content-Type"] = "application/javascript"
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@web_bp.get("/")
def index():
    user = get_current_user()
    if user is not None:
        return _redirect_for_role(user.role)
    categories = (
        db.session.query(ServiceCategory)
        .filter(ServiceCategory.is_active.is_(True))
        .order_by(ServiceCategory.id.asc())
        .all()
    )
    price_rows = (
        db.session.query(
            ProviderService.category_id,
            func.min(ProviderService.indicative_min_price),
            func.max(ProviderService.indicative_max_price),
            func.count(ProviderService.id),
        )
        .join(ProviderProfile, ProviderService.provider_id == ProviderProfile.id)
        .filter(
            ProviderService.is_active.is_(True),
            ProviderProfile.verification_status == "APPROVED",
        )
        .group_by(ProviderService.category_id)
        .all()
    )
    category_price_ranges = {
        cat_id: {
            "min_paise": min_p,
            "max_paise": max_p,
            "provider_count": count_p,
        }
        for cat_id, min_p, max_p, count_p in price_rows
    }
    return render_template(
        "public/landing.html",
        page_title="RoadResQ — Roadside Assistance",
        categories=categories,
        category_price_ranges=category_price_ranges,
    )


@web_bp.get("/providers/info")
def provider_info():
    """Public information page for prospective service providers."""
    return render_template("public/provider_info.html", page_title="Join as Provider — RoadResQ")


@web_bp.get("/health")
def health():
    return jsonify({"status": "ok", "service": "roadresq-web"}), 200


@web_bp.get("/help")
def help_page():
    return render_template("help.html", page_title="Help & About — RoadResQ")


@web_bp.route("/notifications", methods=["GET", "POST"])
@require_auth
def notifications_page():
    from app.models.notification import Notification
    from app.services.notifications import mark_all_read, mark_one_read

    user = get_current_user()
    assert user is not None

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "read_one":
                mark_one_read(user.id, int(request.form["notification_id"]))
            elif action == "open_entity":
                notification = (
                    db.session.query(Notification)
                    .filter(
                        Notification.id == int(request.form["notification_id"]),
                        Notification.user_id == user.id,
                    )
                    .first()
                )
                if notification is None or notification.entity_id is None:
                    raise AppError("NOT_FOUND", "Notification target not found.", 404)
                mark_one_read(user.id, notification.id)
                if notification.entity_type in {"BreakdownRequest", "request"}:
                    target = get_authorized_request(notification.entity_id, user)
                    if user.role == "CUSTOMER":
                        return redirect(url_for("web.customer_request_detail", request_id=target.id))
                    if user.role == "PROVIDER":
                        return redirect(url_for("web.provider_job_detail", request_id=target.id))
                    return redirect(url_for("web.admin_requests"))
            elif action == "read_all":
                mark_all_read(user.id)
                flash("All notifications marked as read.", "success")
        except (AppError, ValueError) as err:
            flash(err.message if isinstance(err, AppError) else "Invalid request.", "danger")
        return redirect(url_for("web.notifications_page"))

    items = (
        db.session.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(50)
        .all()
    )
    return render_template("notifications.html", page_title="Notifications — RoadResQ", notifications=items)


@web_bp.get("/dev/styleguide")
def dev_styleguide():
    """Development-only design system showcase (404 outside development)."""
    if not (current_app.debug or current_app.config.get("ENV_NAME") == "development"):
        raise AppError("NOT_FOUND", "Page not found.", 404)
    from datetime import datetime, timezone

    sample_history = [
        {"new_status": "ACCEPTED", "note": "Provider accepted offer", "created_at": datetime.now(timezone.utc)},
        {"new_status": "ON_THE_WAY", "note": "Heading to Indiranagar", "created_at": datetime.now(timezone.utc)},
    ]
    sample_provider = {
        "provider_id": 1,
        "business_name": "Indiranagar Auto Aid",
        "why_matches": "Admin-verified, Available, covers PIN 560038.",
        "indicative_min_price": 25000,
        "indicative_max_price": 50000,
        "rating_avg": 4.7,
        "rating_count": 12,
    }
    return render_template(
        "dev/styleguide.html",
        page_title="Styleguide — RoadResQ",
        sample_history=sample_history,
        sample_provider=sample_provider,
    )


@web_bp.route("/register", methods=["GET", "POST"])
def register():
    if get_current_user() is not None:
        return _redirect_for_role(get_current_user().role)  # type: ignore[union-attr]

    if request.method == "POST":
        try:
            payload = validate_register_payload(request.form.to_dict())
            user = register_user(**payload)
            session.clear()
            session["user_id"] = user.id
            session["auth_version"] = user.auth_version
            flash("Account created successfully.", "success")
            return _redirect_for_role(user.role)
        except AppError as err:
            return (
                render_template(
                    "auth/register.html",
                    page_title="Register — RoadResQ",
                    error_message=err.message,
                    field_errors=err.fields,
                    form_data=request.form,
                ),
                err.status_code,
            )

    return render_template("auth/register.html", page_title="Register — RoadResQ", field_errors={}, form_data={})


@web_bp.route("/login", methods=["GET", "POST"])
@limiter.limit(lambda: current_app.config["LOGIN_RATE_LIMIT"], methods=["POST"])
def login():
    if get_current_user() is not None:
        return _redirect_for_role(get_current_user().role)  # type: ignore[union-attr]

    if request.method == "POST":
        try:
            payload = validate_login_payload(request.form.to_dict())
            user = authenticate_user(payload["email"], payload["password"])
            session.clear()
            session["user_id"] = user.id
            session["auth_version"] = user.auth_version
            flash("Signed in successfully.", "success")
            return _redirect_for_role(user.role)
        except AppError as err:
            return (
                render_template(
                    "auth/login.html",
                    page_title="Sign In — RoadResQ",
                    error_message=err.message,
                    field_errors=err.fields,
                    form_data=request.form,
                ),
                err.status_code,
            )

    return render_template("auth/login.html", page_title="Sign In — RoadResQ", field_errors={}, form_data={})


@web_bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def forgot_password_page():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip()
        try:
            request_password_reset(
                email,
                build_password_reset_link,
            )
            flash("If an active account uses that email, a reset link has been sent.", "success")
            return redirect(url_for("web.login"))
        except AppError as err:
            return render_template(
                "auth/forgot_password.html",
                page_title="Forgot Password — RoadResQ",
                email=email,
                error_message=err.message,
            ), err.status_code
    return render_template("auth/forgot_password.html", page_title="Forgot Password — RoadResQ", email="")


@web_bp.route("/reset-password", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def reset_password_page():
    token = (request.values.get("token") or "").strip()
    if request.method == "POST":
        try:
            password = validate_new_password(request.form.get("new_password"))
            confirmation = request.form.get("confirm_password") or ""
            if password != confirmation:
                raise AppError(
                    "PASSWORD_MISMATCH",
                    "The passwords do not match.",
                    422,
                    {"confirm_password": ["Passwords do not match."]},
                )
            reset_password(token=token, new_password=password)
            session.clear()
            flash("Password reset successfully. Please sign in.", "success")
            return redirect(url_for("web.login"))
        except AppError as err:
            return render_template(
                "auth/reset_password.html",
                page_title="Reset Password — RoadResQ",
                token=token,
                error_message=err.message,
            ), err.status_code
    return render_template(
        "auth/reset_password.html",
        page_title="Reset Password — RoadResQ",
        token=token,
    )


@web_bp.route("/change-password", methods=["GET", "POST"])
@require_auth
def change_password_page():
    user = get_current_user()
    assert user is not None
    if request.method == "POST":
        try:
            new_password = validate_new_password(request.form.get("new_password"))
            if new_password != (request.form.get("confirm_password") or ""):
                raise AppError("PASSWORD_MISMATCH", "The passwords do not match.", 422)
            change_password(
                user=user,
                current_password=request.form.get("current_password") or "",
                new_password=new_password,
            )
            session.clear()
            flash("Password changed. Please sign in again.", "success")
            return redirect(url_for("web.login"))
        except AppError as err:
            return render_template(
                "auth/change_password.html",
                page_title="Change Password — RoadResQ",
                error_message=err.message,
            ), err.status_code
    return render_template("auth/change_password.html", page_title="Change Password — RoadResQ")


@web_bp.post("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("web.index"))


# ---------------------------------------------------------------------------
# Customer Web Area
# ---------------------------------------------------------------------------


@web_bp.get("/customer/dashboard")
@require_role("CUSTOMER")
def customer_dashboard():
    user = get_current_user()
    assert user is not None
    vehicles = (
        db.session.query(Vehicle)
        .filter(Vehicle.customer_id == user.id, Vehicle.is_active.is_(True))
        .order_by(Vehicle.id.asc())
        .all()
    )
    recent_requests = (
        db.session.query(BreakdownRequest)
        .filter(BreakdownRequest.customer_id == user.id)
        .order_by(BreakdownRequest.created_at.desc())
        .limit(5)
        .all()
    )
    active_request = next(
        (r for r in recent_requests if r.status in {"PENDING", "ACCEPTED", "ON_THE_WAY", "WORK_STARTED"}),
        None,
    )
    active_history = []
    if active_request is not None:
        active_history = (
            db.session.query(RequestStatusHistory)
            .filter(RequestStatusHistory.request_id == active_request.id)
            .order_by(RequestStatusHistory.created_at.asc())
            .all()
        )
    return render_template(
        "dashboards/customer.html",
        page_title="Customer Dashboard — RoadResQ",
        vehicles=vehicles,
        recent_requests=recent_requests,
        active_request=active_request,
        active_history=active_history,
    )


@web_bp.route("/customer/profile", methods=["GET", "POST"])
@require_role("CUSTOMER")
def customer_profile():
    user = get_current_user()
    assert user is not None
    profile = get_or_create_customer_profile(user.id)

    if request.method == "POST":
        try:
            _, profile = update_customer_profile(
                user,
                name=request.form.get("name"),
                phone=request.form.get("phone"),
                preferred_area=request.form.get("preferred_area"),
                emergency_contact=request.form.get("emergency_contact"),
            )
            flash("Profile updated.", "success")
        except AppError as err:
            flash(err.message, "danger")
        return redirect(url_for("web.customer_profile"))

    return render_template(
        "customer/profile.html",
        page_title="My Profile — RoadResQ",
        profile=profile,
    )


@web_bp.route("/customer/vehicles", methods=["GET", "POST"])
@require_role("CUSTOMER")
def customer_vehicles():
    user = get_current_user()
    assert user is not None

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "add":
                payload = validate_vehicle_payload(request.form.to_dict())
                create_vehicle(customer_id=user.id, **payload)
                flash("Vehicle added.", "success")
            elif action == "edit":
                v = get_owned_vehicle(int(request.form["vehicle_id"]), user)
                payload = validate_vehicle_payload(request.form.to_dict())
                update_vehicle(v, **payload)
                flash("Vehicle updated.", "success")
            elif action == "delete":
                v = get_owned_vehicle(int(request.form["vehicle_id"]), user)
                deactivate_vehicle(v)
                flash("Vehicle deactivated.", "info")
        except (AppError, ValueError) as err:
            flash(err.message if isinstance(err, AppError) else "Invalid input.", "danger")
        return redirect(url_for("web.customer_vehicles"))

    vehicles = (
        db.session.query(Vehicle)
        .filter(Vehicle.customer_id == user.id, Vehicle.is_active.is_(True))
        .order_by(Vehicle.id.asc())
        .all()
    )
    return render_template("customer/vehicles.html", page_title="My Vehicles — RoadResQ", vehicles=vehicles)


@web_bp.route("/customer/request/new", methods=["GET", "POST"])
@require_role("CUSTOMER")
def customer_request_new():
    user = get_current_user()
    assert user is not None
    vehicles = (
        db.session.query(Vehicle)
        .filter(Vehicle.customer_id == user.id, Vehicle.is_active.is_(True))
        .all()
    )
    categories = (
        db.session.query(ServiceCategory)
        .filter(ServiceCategory.is_active.is_(True))
        .order_by(ServiceCategory.name.asc())
        .all()
    )

    if request.method == "POST":
        try:
            payload = validate_breakdown_request_payload(request.form.to_dict())
            idem_key = request.form.get("idempotency_key") or None
            _, req_dict = create_breakdown_request(
                customer=user,
                photo_file=request.files.get("photo"),
                idempotency_key=idem_key,
                **payload,
            )
            preferred_raw = (request.form.get("preferred_provider_id") or "").strip()
            offer_sent = False
            if preferred_raw.isdigit():
                try:
                    select_provider_for_request(
                        customer=user,
                        request_id=req_dict["id"],
                        provider_id=int(preferred_raw),
                    )
                    offer_sent = True
                except AppError:
                    pass
            if offer_sent:
                flash(
                    f"Breakdown request submitted and offer sent! Reference: {req_dict['reference_number']}",
                    "success",
                )
            else:
                flash(f"Breakdown request submitted! Reference: {req_dict['reference_number']}", "success")
            return redirect(url_for("web.customer_request_detail", request_id=req_dict["id"]))
        except AppError as err:
            form_values = request.form.to_dict()
            step_fields = {
                1: {"vehicle_id"},
                2: {"category_id"},
                3: {"pin_code", "locality", "landmark"},
                4: {"description", "photo"},
            }
            invalid_fields = set(err.fields or {})
            wizard_step = next(
                (step for step, fields in step_fields.items() if fields & invalid_fields),
                5,
            )
            return (
                render_template(
                    "customer/request_wizard.html",
                    page_title="Request Assistance — RoadResQ",
                    vehicles=vehicles,
                    categories=categories,
                    error_message=err.message,
                    field_errors=err.fields,
                    form_data=form_values,
                    wizard_step=wizard_step,
                ),
                err.status_code,
            )

    import uuid

    return render_template(
        "customer/request_wizard.html",
        page_title="Request Assistance — RoadResQ",
        vehicles=vehicles,
        categories=categories,
        field_errors={},
        form_data={},
        idempotency_key=str(uuid.uuid4()),
    )


@web_bp.get("/customer/requests")
@require_role("CUSTOMER")
def customer_requests():
    user = get_current_user()
    assert user is not None
    status_filter = (request.args.get("filter") or "all").lower()
    query = db.session.query(BreakdownRequest).filter(BreakdownRequest.customer_id == user.id)
    if status_filter == "active":
        query = query.filter(BreakdownRequest.status.in_(["PENDING", "ACCEPTED", "ON_THE_WAY", "WORK_STARTED"]))
    elif status_filter == "completed":
        query = query.filter(BreakdownRequest.status == "COMPLETED")
    elif status_filter == "cancelled":
        query = query.filter(BreakdownRequest.status == "CANCELLED")
    requests_list = query.order_by(BreakdownRequest.created_at.desc()).all()
    return render_template(
        "customer/requests.html",
        page_title="My Requests — RoadResQ",
        requests_list=requests_list,
        status_filter=status_filter,
    )


@web_bp.route("/customer/requests/<int:request_id>", methods=["GET", "POST"])
@require_role("CUSTOMER")
def customer_request_detail(request_id: int):
    user = get_current_user()
    assert user is not None
    expire_overdue_attempts(request_id=request_id)
    req = get_authorized_request(request_id, user)

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "select_provider":
                select_provider_for_request(
                    customer=user,
                    request_id=req.id,
                    provider_id=int(request.form["provider_id"]),
                    idempotency_key=request.form.get("idempotency_key") or None,
                )
                flash("Provider selected and offer sent!", "success")
            elif action == "cancel":
                transition_request_status(
                    actor=user,
                    request_id=req.id,
                    target_status="CANCELLED",
                    note=request.form.get("note"),
                )
                flash("Request cancelled.", "info")
            elif action == "switch_provider":
                withdraw_assignment(
                    actor=user,
                    request_id=req.id,
                    note=request.form.get("note", ""),
                )
                flash("The request is open for another provider.", "info")
            elif action == "quotation_decision":
                decide_quotation(
                    customer=user,
                    request_id=req.id,
                    decision=request.form.get("decision", ""),
                )
                flash("Quotation decision recorded.", "success")
            elif action == "submit_review":
                submit_review(
                    customer=user,
                    request_id=req.id,
                    rating=int(request.form["rating"]),
                    comment=request.form.get("comment"),
                )
                flash("Thank you for your review!", "success")
        except (AppError, ValueError) as err:
            flash(err.message if isinstance(err, AppError) else "Invalid action.", "danger")
        return redirect(url_for("web.customer_request_detail", request_id=req.id))

    attempts = (
        db.session.query(ProviderAttempt)
        .filter(ProviderAttempt.request_id == req.id)
        .order_by(ProviderAttempt.offered_at.desc())
        .all()
    )
    quotations = (
        db.session.query(Quotation)
        .filter(Quotation.request_id == req.id)
        .order_by(Quotation.version.desc())
        .all()
    )
    history = (
        db.session.query(RequestStatusHistory)
        .filter(RequestStatusHistory.request_id == req.id)
        .order_by(RequestStatusHistory.created_at.asc())
        .all()
    )
    review = db.session.query(Review).filter(Review.request_id == req.id).first()
    assigned_provider = (
        db.session.get(ProviderProfile, req.assigned_provider_id)
        if req.assigned_provider_id is not None
        else None
    )
    assigned_provider_user = (
        db.session.get(User, assigned_provider.user_id)
        if assigned_provider is not None and req.status in {"ACCEPTED", "ON_THE_WAY", "WORK_STARTED", "COMPLETED"}
        else None
    )
    active_attempt = next((a for a in attempts if a.outcome == "OFFERED"), None)
    has_active_offer = active_attempt is not None
    sort_by = (request.args.get("sort") or "price").lower()
    if req.status == "PENDING" and not has_active_offer:
        matches, used_demo = find_matching_providers_for_request(req)
    else:
        matches, used_demo = [], False
    if sort_by == "rating" and matches:
        matches = sorted(
            matches,
            key=lambda m: (-(m["rating_avg"] or -1.0), m["indicative_min_price"]),
        )
    return render_template(
        "customer/request_detail.html",
        page_title=f"Request {req.reference_number} — RoadResQ",
        req=req,
        attempts=attempts,
        active_attempt=active_attempt,
        quotations=quotations,
        history=history,
        review=review,
        assigned_provider=assigned_provider,
        assigned_provider_user=assigned_provider_user,
        has_active_offer=has_active_offer,
        matches=matches,
        is_demo_mode=used_demo,
        demo_disclaimer=DEMO_DISCLAIMER if used_demo else None,
        sort_by=sort_by,
    )


@web_bp.post("/requests/<int:request_id>/complaints")
@require_auth
def submit_complaint_web(request_id: int):
    user = get_current_user()
    assert user is not None
    try:
        req = get_authorized_request(request_id, user)
        if user.role not in {"CUSTOMER", "PROVIDER"}:
            raise AppError("FORBIDDEN", "Only customers and assigned providers can submit complaints.", 403)
        subject = (request.form.get("subject") or "").strip()
        description = (request.form.get("description") or "").strip()
        if len(subject) < 3 or len(subject) > 120 or len(description) < 10 or len(description) > 4000:
            raise AppError(
                "VALIDATION_ERROR",
                "Enter a subject and a description between 10 and 4000 characters.",
                422,
            )
        db.session.add(
            Complaint(
                request_id=req.id,
                reporter_user_id=user.id,
                subject=subject,
                description=description,
                status="OPEN",
            )
        )
        db.session.commit()
        flash("Complaint submitted for administrator review.", "success")
    except AppError as err:
        flash(err.message, "danger")
    endpoint = "web.customer_request_detail" if user.role == "CUSTOMER" else "web.provider_job_detail"
    return redirect(url_for(endpoint, request_id=request_id))


@web_bp.route("/admin/complaints", methods=["GET", "POST"])
@require_role("ADMIN")
def admin_complaints():
    admin = get_current_user()
    assert admin is not None
    if request.method == "POST":
        try:
            complaint = db.session.get(Complaint, int(request.form["complaint_id"]))
            status = (request.form.get("status") or "").upper()
            if complaint is None or status not in {"OPEN", "IN_REVIEW", "RESOLVED"}:
                raise AppError("VALIDATION_ERROR", "Select a valid complaint and status.", 422)
            complaint.status = status
            complaint.admin_note = (request.form.get("admin_note") or "").strip()[:4000] or None
            complaint.resolved_by_user_id = admin.id if status == "RESOLVED" else None
            from app.services.audit import log_audit
            from app.services.notifications import create_notification

            log_audit(
                actor_user_id=admin.id,
                action="COMPLAINT_STATUS_UPDATED",
                entity_type="Complaint",
                entity_id=complaint.id,
                metadata={"status": status},
                commit=False,
            )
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
            flash("Complaint updated.", "success")
        except (AppError, ValueError) as err:
            flash(err.message if isinstance(err, AppError) else "Invalid complaint.", "danger")
        return redirect(url_for("web.admin_complaints"))

    complaints = (
        db.session.query(Complaint)
        .order_by(Complaint.created_at.desc(), Complaint.id.desc())
        .limit(200)
        .all()
    )
    return render_template(
        "admin/complaints.html",
        page_title="Complaint Handling — RoadResQ",
        complaints=complaints,
    )


@web_bp.get("/requests/<int:request_id>/photo")
@require_auth
def web_request_photo(request_id: int):
    user = get_current_user()
    assert user is not None
    req = get_authorized_request(request_id, user)
    if not req.photo_path:
        raise AppError("NOT_FOUND", "Photo not found.", 404)
    return send_file(resolve_photo_path(req.photo_path))


# ---------------------------------------------------------------------------
# Provider Web Area (Stage 2)
# ---------------------------------------------------------------------------


@web_bp.route("/provider/dashboard", methods=["GET", "POST"])
@require_role("PROVIDER")
def provider_dashboard():
    user = get_current_user()
    assert user is not None
    provider = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "save_profile":
                payload = validate_provider_profile_payload(request.form.to_dict())
                if provider is None:
                    provider = create_provider_profile(user_id=user.id, **payload)
                    flash("Provider profile submitted for admin verification.", "success")
                else:
                    provider = update_provider_profile(provider, **payload)
                    flash("Provider profile updated.", "success")
            elif action == "toggle_availability" and provider is not None:
                target = request.form.get("availability_status", "")
                set_provider_availability(provider, target)
                flash(f"Availability set to {target}.", "success")
        except AppError as err:
            flash(err.message, "danger")
        return redirect(url_for("web.provider_dashboard"))

    if provider is not None:
        expire_overdue_attempts(provider_id=provider.id)
        pending_count = (
            db.session.query(ProviderAttempt.id)
            .filter(ProviderAttempt.provider_id == provider.id, ProviderAttempt.outcome == "OFFERED")
            .count()
        )
        completed_count = (
            db.session.query(BreakdownRequest.id)
            .filter(
                BreakdownRequest.assigned_provider_id == provider.id,
                BreakdownRequest.status == "COMPLETED",
            )
            .count()
        )
        completed_billing_paise = (
            db.session.query(func.coalesce(func.sum(Quotation.amount), 0))
            .join(BreakdownRequest, BreakdownRequest.id == Quotation.request_id)
            .filter(
                BreakdownRequest.assigned_provider_id == provider.id,
                BreakdownRequest.status == "COMPLETED",
                Quotation.provider_id == provider.id,
                Quotation.status == "ACCEPTED",
            )
            .scalar()
            or 0
        )
        active_job = (
            db.session.query(BreakdownRequest)
            .filter(
                BreakdownRequest.assigned_provider_id == provider.id,
                BreakdownRequest.status.in_(["ACCEPTED", "ON_THE_WAY", "WORK_STARTED"]),
            )
            .order_by(BreakdownRequest.updated_at.desc())
            .first()
        )
    else:
        pending_count = 0
        completed_count = 0
        completed_billing_paise = 0
        active_job = None

    return render_template(
        "dashboards/provider.html",
        page_title="Provider Dashboard — RoadResQ",
        provider=provider,
        pending_count=pending_count,
        completed_count=completed_count,
        completed_billing_paise=completed_billing_paise,
        active_job=active_job,
    )


@web_bp.route("/provider/profile", methods=["GET", "POST"])
@require_role("PROVIDER")
def provider_profile():
    user = get_current_user()
    assert user is not None
    provider = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()

    if request.method == "POST":
        try:
            if request.form.get("action") == "upload_document":
                if provider is None:
                    raise AppError("PROVIDER_PROFILE_REQUIRED", "Submit your business profile before uploading documents.", 409)
                upload = request.files.get("document")
                if upload is None:
                    raise AppError("VALIDATION_ERROR", "Select a verification document.", 422)
                save_provider_document(
                    provider=provider,
                    document_type=request.form.get("document_type", ""),
                    upload=upload,
                )
                flash("Verification document uploaded for review.", "success")
            else:
                payload = validate_provider_profile_payload(request.form.to_dict())
                if provider is None:
                    provider = create_provider_profile(user_id=user.id, **payload)
                    flash("Provider profile submitted for admin verification.", "success")
                else:
                    provider = update_provider_profile(provider, **payload)
                    flash("Provider profile updated.", "success")
        except AppError as err:
            flash(err.message, "danger")
        return redirect(url_for("web.provider_profile"))

    documents = (
        db.session.query(ProviderDocument)
        .filter(ProviderDocument.provider_id == provider.id)
        .order_by(ProviderDocument.document_type.asc())
        .all()
        if provider is not None
        else []
    )
    return render_template(
        "provider/profile.html",
        page_title="Provider Profile — RoadResQ",
        provider=provider,
        documents=documents,
    )


@web_bp.get("/provider/documents/<int:document_id>")
@require_role("PROVIDER")
def provider_document_download(document_id: int):
    user = get_current_user()
    assert user is not None
    profile = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()
    document = db.session.get(ProviderDocument, document_id)
    if profile is None or document is None or document.provider_id != profile.id:
        raise AppError("NOT_FOUND", "Provider document not found.", 404)
    from pathlib import Path

    directory = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    path = (directory / document.stored_filename).resolve()
    if path.parent != directory or not path.is_file():
        raise AppError("NOT_FOUND", "Provider document not found.", 404)
    return send_file(path, as_attachment=True, download_name=document.original_filename)


@web_bp.get("/provider/reviews")
@require_role("PROVIDER")
def provider_reviews():
    user = get_current_user()
    assert user is not None
    provider = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()
    if provider is None:
        flash("Please submit your provider business profile first.", "warning")
        return redirect(url_for("web.provider_dashboard"))
    reviews_list = (
        db.session.query(Review)
        .filter(Review.provider_id == provider.id)
        .order_by(Review.created_at.desc())
        .all()
    )
    completed_count = (
        db.session.query(BreakdownRequest.id)
        .filter(
            BreakdownRequest.assigned_provider_id == provider.id,
            BreakdownRequest.status == "COMPLETED",
        )
        .count()
    )
    return render_template(
        "provider/reviews.html",
        page_title="Reviews & Performance — RoadResQ",
        provider=provider,
        reviews_list=reviews_list,
        completed_count=completed_count,
    )


@web_bp.route("/provider/services", methods=["GET", "POST"])
@require_role("PROVIDER")
def provider_services():
    user = get_current_user()
    assert user is not None
    provider = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()
    if provider is None:
        flash("Please submit your provider business profile first.", "warning")
        return redirect(url_for("web.provider_dashboard"))

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "add_service":
                form = request.form.to_dict()
                # Web form takes rupees or paise; convert rupees if provided
                if "min_rupees" in form and "max_rupees" in form:
                    form["indicative_min_price"] = int(float(form["min_rupees"]) * 100)
                    form["indicative_max_price"] = int(float(form["max_rupees"]) * 100)
                payload = validate_provider_service_payload(form)
                upsert_provider_service(provider, **payload)
                flash("Service saved (price shown as estimate).", "success")
            elif action == "remove_service":
                deactivate_provider_service(provider, int(request.form["service_id"]))
                flash("Service deactivated.", "info")
            elif action == "add_area":
                payload = validate_provider_area_payload(request.form.to_dict())
                upsert_provider_area(provider, **payload)
                flash("PIN coverage area added.", "success")
            elif action == "remove_area":
                deactivate_provider_area(provider, int(request.form["area_id"]))
                flash("PIN coverage area deactivated.", "info")
        except (AppError, ValueError) as err:
            msg = err.message if isinstance(err, AppError) else "Invalid input."
            flash(msg, "danger")
        return redirect(url_for("web.provider_services"))

    categories = (
        db.session.query(ServiceCategory)
        .filter(ServiceCategory.is_active.is_(True))
        .order_by(ServiceCategory.name.asc())
        .all()
    )
    services = (
        db.session.query(ProviderService)
        .filter(ProviderService.provider_id == provider.id, ProviderService.is_active.is_(True))
        .all()
    )
    areas = (
        db.session.query(ProviderArea)
        .filter(ProviderArea.provider_id == provider.id, ProviderArea.is_active.is_(True))
        .all()
    )
    return render_template(
        "provider/services.html",
        page_title="Services & PIN Areas — RoadResQ",
        provider=provider,
        categories=categories,
        services=services,
        areas=areas,
    )


@web_bp.route("/provider/requests", methods=["GET", "POST"])
@require_role("PROVIDER")
def provider_requests():
    user = get_current_user()
    assert user is not None
    provider = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()
    if provider is None:
        flash("Please submit your provider business profile first.", "warning")
        return redirect(url_for("web.provider_dashboard"))

    expire_overdue_attempts(provider_id=provider.id)

    if request.method == "POST":
        action = request.form.get("action")
        try:
            req_id = int(request.form["request_id"])
            if action == "accept":
                accept_attempt(provider_user=user, request_id=req_id)
                flash("Request accepted! You are now assigned to this job.", "success")
            elif action == "reject":
                reject_attempt(
                    provider_user=user,
                    request_id=req_id,
                    reason=request.form.get("reason", ""),
                )
                flash("Request rejected.", "info")
            elif action == "submit_quotation":
                labour = request.form.get("labour_rupees")
                parts = request.form.get("parts_rupees")
                extra = request.form.get("additional_rupees")
                svc_desc = (request.form.get("service_description") or "").strip()
                raw_notes = (request.form.get("notes") or "").strip()
                if labour is not None or parts is not None or extra is not None:
                    l_paise = int(round(float(labour or 0) * 100))
                    p_paise = int(round(float(parts or 0) * 100))
                    e_paise = int(round(float(extra or 0) * 100))
                    if l_paise < 0 or p_paise < 0 or e_paise < 0:
                        raise ValueError("Charges cannot be negative")
                    amount_paise = l_paise + p_paise + e_paise
                    parts_summary = []
                    if svc_desc:
                        parts_summary.append(svc_desc)
                    from app.services.ui_helpers import format_paise

                    parts_summary.append(
                        f"Labour {format_paise(l_paise)}, Parts {format_paise(p_paise)}, Additional {format_paise(e_paise)}"
                    )
                    if raw_notes:
                        parts_summary.append(raw_notes)
                    notes_val: str | None = " | ".join(parts_summary)
                else:
                    amount_paise = int(round(float(request.form["amount_rupees"]) * 100))
                    notes_val = raw_notes or None
                submit_quotation(
                    provider_user=user,
                    request_id=req_id,
                    amount=amount_paise,
                    notes=notes_val,
                )
                flash("Quotation submitted.", "success")
            elif action == "update_status":
                target_status = request.form.get("status", "")
                if target_status.strip().upper() == "CANCELLED":
                    withdraw_assignment(
                        actor=user,
                        request_id=req_id,
                        note=request.form.get("note", ""),
                    )
                else:
                    transition_request_status(
                        actor=user,
                        request_id=req_id,
                        target_status=target_status,
                        note=request.form.get("note"),
                    )
                flash("Request status updated.", "success")
        except (AppError, ValueError) as err:
            flash(err.message if isinstance(err, AppError) else "Invalid request.", "danger")
        return redirect(url_for("web.provider_requests"))

    tab = (request.args.get("tab") or "all").lower()
    query = (
        db.session.query(ProviderAttempt, BreakdownRequest)
        .join(BreakdownRequest, BreakdownRequest.id == ProviderAttempt.request_id)
        .filter(ProviderAttempt.provider_id == provider.id)
    )
    if tab == "inbox":
        query = query.filter(ProviderAttempt.outcome == "OFFERED")
    elif tab == "active":
        query = query.filter(
            ProviderAttempt.outcome == "ACCEPTED",
            BreakdownRequest.status.in_(["ACCEPTED", "ON_THE_WAY", "WORK_STARTED"]),
        )
    elif tab == "completed":
        query = query.filter(
            ProviderAttempt.outcome == "ACCEPTED",
            BreakdownRequest.status == "COMPLETED",
        )
    items = query.order_by(ProviderAttempt.offered_at.desc()).all()
    offer_snapshot = [
        {"id": attempt.id, "outcome": attempt.outcome, "status": req.status}
        for attempt, req in items
    ]
    return render_template(
        "provider/requests.html",
        page_title="Incoming & Assigned Requests — RoadResQ",
        provider=provider,
        items=items,
        offer_snapshot=offer_snapshot,
        tab=tab,
    )


@web_bp.get("/provider/requests/updates")
@require_role("PROVIDER")
def provider_request_updates():
    user = get_current_user()
    assert user is not None
    provider = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()
    if provider is None:
        raise AppError("NOT_FOUND", "Provider profile not found.", 404)
    expire_overdue_attempts(provider_id=provider.id)
    attempts = (
        db.session.query(ProviderAttempt, BreakdownRequest)
        .join(BreakdownRequest, BreakdownRequest.id == ProviderAttempt.request_id)
        .filter(ProviderAttempt.provider_id == provider.id)
        .order_by(ProviderAttempt.offered_at.desc())
        .all()
    )
    tab = (request.args.get("tab") or "all").lower()
    if tab == "inbox":
        attempts = [(attempt, req) for attempt, req in attempts if attempt.outcome == "OFFERED"]
    elif tab == "active":
        attempts = [
            (attempt, req) for attempt, req in attempts
            if attempt.outcome == "ACCEPTED" and req.status in {"ACCEPTED", "ON_THE_WAY", "WORK_STARTED"}
        ]
    elif tab == "completed":
        attempts = [
            (attempt, req) for attempt, req in attempts
            if attempt.outcome == "ACCEPTED" and req.status == "COMPLETED"
        ]
    return jsonify({
        "items": [
            {
                "attempt_id": attempt.id,
                "request_id": req.id,
                "outcome": attempt.outcome,
                "status": req.status,
                "updated_at": req.updated_at.isoformat() if req.updated_at else None,
            }
            for attempt, req in attempts
        ]
    }), 200


@web_bp.get("/provider/requests/<int:request_id>")
@require_role("PROVIDER")
def provider_job_detail(request_id: int):
    user = get_current_user()
    assert user is not None
    provider = db.session.query(ProviderProfile).filter(ProviderProfile.user_id == user.id).first()
    if provider is None:
        raise AppError("NOT_FOUND", "Provider profile not found.", 404)
    expire_overdue_attempts(request_id=request_id)
    req = get_authorized_request(request_id, user)
    attempt = (
        db.session.query(ProviderAttempt)
        .filter(ProviderAttempt.request_id == req.id, ProviderAttempt.provider_id == provider.id)
        .first()
    )
    quotations = (
        db.session.query(Quotation)
        .filter(Quotation.request_id == req.id)
        .order_by(Quotation.version.desc())
        .all()
    )
    history = (
        db.session.query(RequestStatusHistory)
        .filter(RequestStatusHistory.request_id == req.id)
        .order_by(RequestStatusHistory.created_at.asc())
        .all()
    )
    # Privacy: reveal customer name & phone ONLY after provider acceptance
    customer_contact = None
    if req.assigned_provider_id == provider.id and req.status in {"ACCEPTED", "ON_THE_WAY", "WORK_STARTED", "COMPLETED"}:
        customer_contact = db.session.get(User, req.customer_id)

    return render_template(
        "provider/job_detail.html",
        page_title=f"Job {req.reference_number} — RoadResQ",
        provider=provider,
        req=req,
        attempt=attempt,
        quotations=quotations,
        history=history,
        customer_contact=customer_contact,
    )


# ---------------------------------------------------------------------------
# Admin Web Area (Stage 2)
# ---------------------------------------------------------------------------


@web_bp.get("/admin/dashboard")
@require_role("ADMIN")
def admin_dashboard():
    stats = {
        "total_users": db.session.query(User.id).count(),
        "pending_providers": db.session.query(ProviderProfile.id)
        .filter(ProviderProfile.verification_status == "PENDING_VERIFICATION")
        .count(),
        "approved_providers": db.session.query(ProviderProfile.id)
        .filter(ProviderProfile.verification_status == "APPROVED")
        .count(),
        "active_categories": db.session.query(ServiceCategory.id)
        .filter(ServiceCategory.is_active.is_(True))
        .count(),
        "active_requests": db.session.query(BreakdownRequest.id)
        .filter(BreakdownRequest.status.in_(["PENDING", "ACCEPTED", "ON_THE_WAY", "WORK_STARTED"]))
        .count(),
        "completed_requests": db.session.query(BreakdownRequest.id)
        .filter(BreakdownRequest.status == "COMPLETED")
        .count(),
    }
    return render_template("dashboards/admin.html", page_title="Admin Overview — RoadResQ", stats=stats)


@web_bp.get("/admin/analytics")
@require_role("ADMIN")
def admin_analytics():
    return render_template(
        "admin/analytics.html",
        page_title="Request Analytics — RoadResQ",
        analytics=get_request_analytics(),
    )


@web_bp.route("/admin/verification", methods=["GET", "POST"])
@require_role("ADMIN")
def admin_verification():
    admin = get_current_user()
    assert admin is not None

    if request.method == "POST":
        try:
            decide_provider_verification(
                admin_user_id=admin.id,
                provider_id=int(request.form["provider_id"]),
                decision=request.form.get("decision", ""),
                note=request.form.get("note"),
            )
            flash("Provider verification updated and audit logged.", "success")
        except (AppError, ValueError) as err:
            msg = err.message if isinstance(err, AppError) else "Invalid request."
            flash(msg, "danger")
        return redirect(url_for("web.admin_verification"))

    status_filter = (request.args.get("status") or "PENDING_VERIFICATION").upper()
    q = (request.args.get("q") or "").strip()
    query = db.session.query(ProviderProfile)
    if status_filter != "ALL":
        query = query.filter(ProviderProfile.verification_status == status_filter)
    if q:
        query = query.filter(ProviderProfile.business_name.ilike(f"%{q}%"))
    providers = query.order_by(ProviderProfile.created_at.desc()).all()
    documents_by_provider: dict[int, list[ProviderDocument]] = {item.id: [] for item in providers}
    if providers:
        for document in (
            db.session.query(ProviderDocument)
            .filter(ProviderDocument.provider_id.in_([item.id for item in providers]))
            .order_by(ProviderDocument.created_at.desc())
            .all()
        ):
            documents_by_provider[document.provider_id].append(document)
    return render_template(
        "admin/verification.html",
        page_title="Provider Verification — RoadResQ",
        providers=providers,
        documents_by_provider=documents_by_provider,
        status_filter=status_filter,
        q=q,
    )


@web_bp.post("/admin/provider-documents/<int:document_id>/decision")
@require_role("ADMIN")
def admin_provider_document_decision(document_id: int):
    admin = get_current_user()
    assert admin is not None
    try:
        decide_provider_document(
            admin_user_id=admin.id,
            document_id=document_id,
            decision=request.form.get("decision", ""),
            note=request.form.get("note"),
        )
        flash("Provider document review saved.", "success")
    except AppError as err:
        flash(err.message, "danger")
    return redirect(url_for("web.admin_verification"))


@web_bp.get("/admin/provider-documents/<int:document_id>/file")
@require_role("ADMIN")
def admin_provider_document_download(document_id: int):
    document = db.session.get(ProviderDocument, document_id)
    if document is None:
        raise AppError("NOT_FOUND", "Provider document not found.", 404)
    from pathlib import Path

    directory = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    path = (directory / document.stored_filename).resolve()
    if path.parent != directory or not path.is_file():
        raise AppError("NOT_FOUND", "Provider document not found.", 404)
    return send_file(path, as_attachment=True, download_name=document.original_filename)


@web_bp.route("/admin/users", methods=["GET", "POST"])
@require_role("ADMIN")
def admin_users():
    admin = get_current_user()
    assert admin is not None

    if request.method == "POST":
        from app.services.audit import log_audit

        try:
            target = db.session.get(User, int(request.form["user_id"]))
            action = (request.form.get("action") or "").lower()
            if target is not None and target.id != admin.id:
                old_status = target.account_status
                if action == "suspend":
                    target.account_status = "SUSPENDED"
                elif action == "activate":
                    target.account_status = "ACTIVE"
                log_audit(
                    actor_user_id=admin.id,
                    action=f"USER_{action.upper()}",
                    entity_type="User",
                    entity_id=target.id,
                    metadata={"old_status": old_status, "new_status": target.account_status},
                    commit=False,
                )
                db.session.commit()
                flash(f"User {target.email} updated to {target.account_status}.", "success")
        except (AppError, ValueError) as err:
            flash(err.message if isinstance(err, AppError) else "Invalid request.", "danger")
        return redirect(url_for("web.admin_users"))

    q = (request.args.get("q") or "").strip()
    role_filter = (request.args.get("role") or "ALL").upper()
    page = request.args.get("page", default=1, type=int) or 1
    query = db.session.query(User)
    if role_filter in {"CUSTOMER", "PROVIDER", "ADMIN"}:
        query = query.filter(User.role == role_filter)
    if q:
        query = query.filter((User.name.ilike(f"%{q}%")) | (User.email.ilike(f"%{q}%")))
    pagination = db.paginate(query.order_by(User.id.desc()).statement, page=max(1, page), per_page=20, error_out=False)
    return render_template(
        "admin/users.html",
        page_title="User Management — RoadResQ",
        users_list=pagination.items,
        pagination=pagination,
        q=q,
        role_filter=role_filter,
    )


@web_bp.route("/admin/providers", methods=["GET", "POST"])
@require_role("ADMIN")
def admin_providers():
    admin = get_current_user()
    assert admin is not None
    if request.method == "POST" and request.form.get("action") == "reset_demo":
        from app.services.audit import log_audit
        from app.services.demo_providers import reset_demo_data

        counts = reset_demo_data()
        log_audit(
            actor_user_id=admin.id,
            action="DEMO_DATA_RESET",
            entity_type="DemoProvider",
            entity_id=None,
            metadata=counts,
            commit=True,
        )
        flash(
            f"Demo data reset ({counts['deleted_demo_requests']} demo request(s), "
            f"{counts['deleted_demo_providers']} demo provider(s) removed).",
            "info",
        )
        return redirect(url_for("web.admin_providers"))

    q = (request.args.get("q") or "").strip()
    status_filter = (request.args.get("status") or "ALL").upper()
    demo_filter = (request.args.get("demo") or "ALL").upper()
    page = request.args.get("page", default=1, type=int) or 1
    query = db.session.query(ProviderProfile)
    if status_filter in {"PENDING_VERIFICATION", "APPROVED", "REJECTED", "SUSPENDED"}:
        query = query.filter(ProviderProfile.verification_status == status_filter)
    if demo_filter == "REAL":
        query = query.filter(ProviderProfile.is_demo.is_(False))
    elif demo_filter == "DEMO":
        query = query.filter(ProviderProfile.is_demo.is_(True))
    if q:
        query = query.filter(ProviderProfile.business_name.ilike(f"%{q}%"))
    pagination = db.paginate(query.order_by(ProviderProfile.id.desc()).statement, page=max(1, page), per_page=20, error_out=False)
    has_demo_records = db.session.query(ProviderProfile.id).filter(ProviderProfile.is_demo.is_(True)).first() is not None
    return render_template(
        "admin/providers.html",
        page_title="Provider Management — RoadResQ",
        providers=pagination.items,
        pagination=pagination,
        q=q,
        status_filter=status_filter,
        demo_filter=demo_filter,
        has_demo_records=has_demo_records,
    )


@web_bp.route("/admin/categories", methods=["GET", "POST"])
@require_role("ADMIN")
def admin_categories():
    admin = get_current_user()
    assert admin is not None

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "create":
                payload = validate_category_payload(request.form.to_dict())
                create_category(admin_user_id=admin.id, **payload)
                flash("Category created.", "success")
            elif action == "toggle_quotation":
                cat = db.session.get(ServiceCategory, int(request.form["category_id"]))
                if cat:
                    update_category(
                        admin_user_id=admin.id,
                        category_id=cat.id,
                        requires_quotation=not cat.requires_quotation,
                    )
                    flash(f"Updated quotation rule for {cat.name}.", "success")
            elif action == "toggle_active":
                cat = db.session.get(ServiceCategory, int(request.form["category_id"]))
                if cat:
                    update_category(
                        admin_user_id=admin.id,
                        category_id=cat.id,
                        is_active=not cat.is_active,
                    )
                    flash(f"Updated active state for {cat.name}.", "success")
        except (AppError, ValueError) as err:
            msg = err.message if isinstance(err, AppError) else "Invalid request."
            flash(msg, "danger")
        return redirect(url_for("web.admin_categories"))

    categories = db.session.query(ServiceCategory).order_by(ServiceCategory.id.asc()).all()
    return render_template(
        "admin/categories.html",
        page_title="Service Categories — RoadResQ",
        categories=categories,
    )


@web_bp.get("/admin/audit")
@require_role("ADMIN")
def admin_audit():
    action_q = (request.args.get("action") or "").strip()
    page = request.args.get("page", default=1, type=int) or 1
    query = db.session.query(AuditLog)
    if action_q:
        query = query.filter(AuditLog.action.ilike(f"%{action_q}%"))
    pagination = db.paginate(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).statement,
        page=max(1, page),
        per_page=25,
        error_out=False,
    )
    return render_template(
        "admin/audit.html",
        page_title="Audit Log — RoadResQ",
        logs=pagination.items,
        pagination=pagination,
        action_q=action_q,
    )


@web_bp.get("/admin/requests")
@require_role("ADMIN")
def admin_requests():
    q = (request.args.get("q") or "").strip()
    status_filter = (request.args.get("status") or "ALL").upper()
    demo_filter = (request.args.get("demo") or "ALL").upper()
    page = request.args.get("page", default=1, type=int) or 1
    query = db.session.query(BreakdownRequest)
    if status_filter in {"PENDING", "ACCEPTED", "ON_THE_WAY", "WORK_STARTED", "COMPLETED", "CANCELLED"}:
        query = query.filter(BreakdownRequest.status == status_filter)
    if demo_filter == "REAL":
        query = query.filter(BreakdownRequest.is_demo.is_(False))
    elif demo_filter == "DEMO":
        query = query.filter(BreakdownRequest.is_demo.is_(True))
    if q:
        query = query.filter(
            (BreakdownRequest.reference_number.ilike(f"%{q}%"))
            | (BreakdownRequest.pin_code.ilike(f"%{q}%"))
            | (BreakdownRequest.locality.ilike(f"%{q}%"))
        )
    pagination = db.paginate(
        query.order_by(BreakdownRequest.created_at.desc(), BreakdownRequest.id.desc()).statement,
        page=max(1, page),
        per_page=20,
        error_out=False,
    )
    return render_template(
        "admin/requests.html",
        page_title="Request Monitor — RoadResQ",
        requests_list=pagination.items,
        pagination=pagination,
        q=q,
        status_filter=status_filter,
        demo_filter=demo_filter,
    )


@web_bp.route("/admin/requests/<int:request_id>", methods=["GET", "POST"])
@require_role("ADMIN")
def admin_request_detail(request_id: int):
    admin = get_current_user()
    assert admin is not None
    req = db.session.get(BreakdownRequest, request_id)
    if req is None:
        raise AppError("NOT_FOUND", "Breakdown request not found.", 404)

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "cancel":
                transition_request_status(
                    actor=admin,
                    request_id=req.id,
                    target_status="CANCELLED",
                    note=request.form.get("note"),
                )
                flash("Request cancelled.", "info")
            elif action == "reassign":
                if req.status in {"ACCEPTED", "ON_THE_WAY"}:
                    withdraw_assignment(
                        actor=admin,
                        request_id=req.id,
                        note=request.form.get("note", ""),
                    )
                select_provider_for_request(
                    customer=admin,
                    request_id=req.id,
                    provider_id=int(request.form["provider_id"]),
                    idempotency_key=request.form.get("idempotency_key"),
                )
                flash("New provider offer sent.", "success")
        except (AppError, ValueError) as err:
            flash(err.message if isinstance(err, AppError) else "Invalid request.", "danger")
        return redirect(url_for("web.admin_request_detail", request_id=req.id))

    req = db.session.get(BreakdownRequest, request_id)
    assert req is not None
    active_offer = (
        db.session.query(ProviderAttempt.id)
        .filter(ProviderAttempt.request_id == req.id, ProviderAttempt.outcome == "OFFERED")
        .first()
    )
    matches = find_matching_providers(req) if req.status == "PENDING" and active_offer is None else []
    attempts = (
        db.session.query(ProviderAttempt)
        .filter(ProviderAttempt.request_id == req.id)
        .order_by(ProviderAttempt.offered_at.desc())
        .all()
    )
    history = (
        db.session.query(RequestStatusHistory)
        .filter(RequestStatusHistory.request_id == req.id)
        .order_by(RequestStatusHistory.created_at.asc())
        .all()
    )
    return render_template(
        "admin/request_detail.html",
        page_title=f"Admin Request {req.reference_number} — RoadResQ",
        req=req,
        matches=matches,
        attempts=attempts,
        history=history,
    )


@web_bp.get("/admin/requests/export.csv")
@require_role("ADMIN")
def admin_requests_csv():
    import csv
    import io
    from flask import Response

    q = (request.args.get("q") or "").strip()
    status_filter = (request.args.get("status") or "ALL").upper()
    query = db.session.query(BreakdownRequest)
    if status_filter in {"PENDING", "ACCEPTED", "ON_THE_WAY", "WORK_STARTED", "COMPLETED", "CANCELLED"}:
        query = query.filter(BreakdownRequest.status == status_filter)
    if q:
        query = query.filter(
            (BreakdownRequest.reference_number.ilike(f"%{q}%"))
            | (BreakdownRequest.pin_code.ilike(f"%{q}%"))
            | (BreakdownRequest.locality.ilike(f"%{q}%"))
        )
    rows = query.order_by(BreakdownRequest.created_at.desc()).limit(1000).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Reference", "PIN", "Locality", "Status", "Provider ID", "Created UTC"])
    for r in rows:
        writer.writerow([r.reference_number, r.pin_code, r.locality, r.status, r.assigned_provider_id or "", r.created_at.isoformat() if r.created_at else ""])

    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=roadresq_requests.csv"},
    )
