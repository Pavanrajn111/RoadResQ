# RoadResQ — Security & Privacy Audit

**Audit Date:** 2026-12-13  
**Scope:** Flask backend (`backend/app/`), Web templates & PWA service worker (`backend/app/templates/`, `backend/app/static/`), Flutter Android client (`mobile/lib/`).

---

## Executive Summary

| Severity | Open | Fixed / Mitigated |
| --- | ---: | ---: |
| Critical | 0 | 0 |
| High | 0 | 0 |
| Medium | 1 | 0 (Deployment architecture) |
| Low | 1 | 0 (Accepted per scope) |
| Informational | 3 | 3 |

No unresolved **Critical** or **High** security or privacy defects were found in the current codebase.

---

## Verified Controls

1. **Authentication & Session Security (`auth_service.py`, `passwords.py`)**
   - Passwords hashed with Argon2id (`argon2-cffi`).
   - Short-lived JWT access tokens (15m) + rotating `RefreshSession` tokens with family-wide revocation on reuse (`test_refresh_token_rotation_and_reuse_revokes_family`).
   - Password reset uses one-time tokens + `auth_version` invalidation (`4b4af013d9ec`).
   - Admin self-registration is rejected at validator and service layers (`test_register_validator_rejects_admin_role_and_bad_inputs`).
   - Login endpoints are rate-limited via `Flask-Limiter` (`test_login_rate_limiting_returns_429`).

2. **Access Control & Pre-Acceptance Privacy (`authz.py`, `api_v1.py`, `web.py`)**
   - `require_role` and `get_authorized_request` enforce strict ownership/assignment checks and return `404` for unauthorized access to prevent IDOR enumeration (`test_require_owner_or_assigned_returns_404_for_unauthorized`).
   - `GET /api/v1/requests/<id>` and `GET /api/v1/provider/requests` omit `customer_contact` before `ACCEPTED` and omit `assigned_provider.phone` before `ACCEPTED` (`test_provider_pre_acceptance_privacy_and_u4_screens`).
   - Provider verification documents and breakdown photos are stored outside `static/` and served only through authorized endpoints (`test_provider_document_upload_is_private_and_admin_reviewable`, `test_photo_upload_validation_exif_strip_and_authorization`).

3. **CSRF, XSS, SQL Injection & Headers (`csrf.py`, `__init__.py`, `templates/`)**
   - Web state-changing requests (`POST`/`PUT`/`PATCH`/`DELETE` outside `/api/`) enforce CSRF tokens (`test_web_csrf_enforced_when_enabled`).
   - Jinja2 auto-escaping is active; dynamic DOM rendering in `request_wizard.html` and `request_detail.html` uses `textContent` / `createElement` rather than `innerHTML`.
   - All DB queries use SQLAlchemy ORM / bound parameters.
   - Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, CSP) are verified by `test_security_headers_present_on_web_and_api`.

4. **File Upload Hardening (`uploads.py`)**
   - Enforces `MAX_UPLOAD_SIZE_BYTES` (5 MB), `Image.MAX_IMAGE_PIXELS = 16_000_000`, `4096x4096` max dimensions, strict format allowlist (`JPEG`, `PNG`, `WEBP`), UUID filenames, and full Pillow re-encoding to strip EXIF/GPS metadata.

5. **PWA Service Worker (`backend/app/static/sw.js`)**
   - Only caches `/offline` and `/static/*` GET assets; explicitly skips `/api/` and never caches authenticated HTML responses.

6. **Production Configuration Guards (`backend/app/__init__.py`)**
   - Startup fails fast in `ENV_NAME == "production"` if `SECRET_KEY` / `JWT_SECRET_KEY` use placeholder markers, `DATABASE_URL` is missing, `UPLOAD_FOLDER` is not an absolute directory, or `PUBLIC_BASE_URL` is not a clean `https://` origin.

---

## Findings

### [Medium] Local Filesystem Upload Persistence on Ephemeral Hosts
- **Location:** `backend/app/services/uploads.py`, `backend/app/config.py` (`UPLOAD_FOLDER`)
- **Risk:** On PaaS platforms with ephemeral container filesystems (e.g., Render free tier or stateless containers without a mounted volume), uploaded breakdown photos and provider verification documents are lost across redeploys/restarts.
- **Mitigation / Recommendation:** Mount a persistent disk/volume at the absolute `UPLOAD_FOLDER` path (enforced by `__init__.py` in production) and include `UPLOAD_FOLDER` in backup procedures. Documented in `docs/DEPLOYMENT.md`.

### [Low] Direct Browser Reverse-Geocoding Request to OpenStreetMap Nominatim
- **Location:** `backend/app/templates/customer/request_wizard.html` (`useLocationBtn`)
- **Risk:** Optional "Use my location" sends user coordinates directly from the browser to `nominatim.openstreetmap.org`, subject to Nominatim's public rate-limit/usage policy.
- **Mitigation:** User-initiated only (explicit button click), clearly disclosed in UI copy, and manual PIN/locality/landmark entry remains the primary fallback.

### [Informational] Verified Cleanups Completed During Audit
- Removed synthetic provider fallback (`get_demo_indian_shops`) so matching never fabricates ratings or shop data.
- Added missing `REQUEST_SUBMITTED` and `COMPLAINT_UPDATED` in-app notifications.
- Replaced `window.alert()` calls with accessible toast notifications.
