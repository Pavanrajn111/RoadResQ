# RoadResQ — Software Requirements Specification (SRS)

**Version:** 1.0 (Academic Prototype P0)
**Date:** 5 December 2026
**Authors:** Pavan Raj N (PM & QA/Docs Lead), Nikhil K (Backend Lead: Requests & Security), Karthik Kumar A M (Backend & Data Lead: Providers & Admin), Ram Charan N (Frontend & UX Lead)

---

## 1. Purpose & Product Scope

RoadResQ coordinates roadside breakdown assistance between vehicle owners (customers) and administrator-verified local service providers.

> **Safety & Scope Disclaimer:** RoadResQ is **not** an emergency service. In immediate danger or a medical/police/fire emergency, users must contact local emergency services. The initial release (P0) has **no live GPS tracking**, **no guaranteed ETA**, **no online payments**, and **no push notifications**. All indicative prices are labelled as **estimates** until a quotation is confirmed.

### 1.1 Supported Clients & Shared Backend
- **Backend:** Python / Flask application factory, SQLAlchemy 2.x, Alembic migrations, SQLite (dev/demo with `PRAGMA foreign_keys=ON`), PostgreSQL-compatible.
- **Web Client:** Jinja2 + Bootstrap 5 + vanilla JS (`#0B1F3A`, `#FF9F1C`, `#F6F8FB`).
- **Android Client:** Flutter / Dart (`dio`, `flutter_riverpod`, `go_router`, `flutter_secure_storage`, `image_picker`) using the same `/api/v1` backend.

---

## 2. User Roles

| Role | Capabilities | Restrictions |
|---|---|---|
| **Customer** | Register/sign in, manage own vehicles, submit breakdown requests with optional photo, view matching providers, select provider, cancel while `PENDING`, accept/decline quotations, view summary/history, submit 1 review after `COMPLETED`. | Cannot alter provider assignment, price, or status via client edits; cannot access other customers' requests or photos; cannot review before `COMPLETED`. |
| **Service Provider** | Register business profile (`PENDING_VERIFICATION`), configure services/PIN areas/availability after approval, accept/reject offered requests, submit/revise quotations, advance allowed job statuses. | Cannot self-approve; cannot accept beyond `max_active_jobs`; cannot access unassigned requests. |
| **Administrator** | Web-only dashboard; approve/reject/suspend providers; manage `ServiceCategory` (`requires_quotation`, `is_active`); monitor requests; inspect `AuditLog`. | All admin actions are audit-logged. |

---

## 3. Functional Requirements (P0)

- **Authentication (`FR-AUTH-01..05`):** Registration with unique email, Argon2id password hashing, web session + CSRF, mobile 15-min JWT + rotating `RefreshSession` (with reuse family revocation), login rate limiting, `require_role` (403) and `require_owner_or_assigned` (404).
- **Customer & Vehicles (`FR-CUS-01`, `FR-VEH-01..04`):** Profile view/update, two-wheeler/four-wheeler CRUD with soft-deactivation, ownership enforcement on requests.
- **Provider & Admin (`FR-PRO-01..06`, `FR-ADM-01..04`):** `PENDING_VERIFICATION` onboarding, admin verification queue, `ServiceCategory.requires_quotation`, indicative prices in integer paise, 6-digit PIN coverage, availability (`AVAILABLE`/`OFFLINE`/`BUSY`), `AuditLog`.
- **Breakdown Request & Idempotency (`FR-REQ-01..09`):** Wizard, unique `RRQ-YYYYMMDD-XXXXXX` reference numbers, Pillow image validation (re-encoded, EXIF stripped, private storage), `IdempotencyRecord` (24h TTL, 409 on payload mismatch).
- **Matching & Response (`FR-MAT-01..04`, `FR-RES-01..04`):** Deterministic matching (approved, available, below `max_active_jobs`, matching category & PIN, excluding prior rejected/timed-out providers), `ProviderAttempt` (`OFFERED`/`ACCEPTED`/`REJECTED`/`NO_RESPONSE`/`CANCELLED`), lazy 10-min timeout, SQLite `BEGIN IMMEDIATE` atomic acceptance.
- **Quotations, StatusMachine & Reviews (`FR-Q-01..03`, `FR-STAT-01..04`, `FR-SUM-01..02`, `FR-REV-01..02`):** Versioned quotations, central `StatusMachine`, `RequestStatusHistory` in same transaction, `WORK_STARTED` quotation gate, service summary, single 1–5 review after `COMPLETED`.

---

## 4. Non-Functional Requirements
- **Security:** Argon2id, HttpOnly/SameSite=Lax cookies + CSRF, security headers (`nosniff`, `DENY`, `Permissions-Policy: geolocation=(self)`), parameterised ORM queries, private photo storage. Location is requested only after an explicit user action; reverse lookup sends coordinates to the configured geocoding service.
- **Data Integrity:** UTC timestamps in DB, IST presentation, integer paise currency, SQLite `PRAGMA foreign_keys=ON`, `CHECK` and `UNIQUE` constraints, soft deactivation.
- **Usability & Accessibility:** Skip-to-main link, text + icon status badges (never colour alone), 40px+ web / 48dp mobile touch targets, polling pauses when tab hidden and stops at terminal states.
