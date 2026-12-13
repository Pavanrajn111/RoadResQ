# RoadResQ — Implementation Master Plan

**Audit Date:** 2026-12-13  
**Baseline Test Result:** `59 passed` (`backend\.venv\Scripts\python.exe -m pytest backend/tests -q`, `21.95s`, `14` SQLAlchemy legacy-query warnings)  
**Alembic Head:** `62fa1c4d2e90 (head)`  
**Local Toolchain:** Python 3.11.9 (`backend\.venv`), Git, SQLite; Flutter SDK not installed locally (CI runs `flutter-tests` on `ubuntu-latest`).

---

## 1. Repository Audit Findings

### 1.1 Working Features
- **Backend Core (`backend/app/`)**: Flask 3.1.0 app factory, SQLAlchemy 2.0.36, Flask-Migrate/Alembic (6 migrations up to `62fa1c4d2e90`), Argon2id password hashing, 15m JWT + rotating `RefreshSession` with family revocation, CSRF protection on web routes, Flask-Limiter rate limiting, `Upload` Pillow re-encoding + EXIF stripping, idempotency keys, deterministic provider matching, `BEGIN IMMEDIATE` concurrency-safe provider selection, status machine, quotations, reviews, complaints, notifications, and admin analytics/audit logs.
- **Web App (`backend/app/templates/`, `static/`)**: Self-hosted Bootstrap 5.3.3 + Bootstrap Icons (zero runtime CDN), light/dark theme persistence, PWA manifest + offline page + static-only service worker, role-aware navigation, public landing/info/help pages, customer/provider/admin dashboards, comparison modal, polling.
- **Android App (`mobile/lib/`)**: Material 3 light/dark themes, Riverpod + GoRouter + Dio single-flight token refresh + `flutter_secure_storage`, Customer & Provider bottom-nav shells, onboarding/auth, wizard, request tracking, notifications, and 5 test files under `mobile/test/`.

### 1.2 Issues, Gaps & Priorities Identified
1. **Non-Negotiable Rule Compliance (High Priority — Stage 2):**
   - `get_demo_indian_shops()` in `backend/app/services/matching.py`, `backend/app/routes/api_v1.py`, and `backend/app/templates/customer/request_detail.html` injects synthetic shop listings, ratings, and prices when a PIN has no DB providers. **Must be removed** to comply with Part 2 Rules 3 & 4 (no mock/fake ratings or shops) and Part 3.6 (clear empty state + sensible retry/alternative action when no eligible provider exists).
2. **OpenAPI & API Docs Sync (High Priority — Stage 2):**
   - `GET /api/v1/providers/match-preview` exists in `api_v1.py` but is missing from `docs/openapi.yaml` and `docs/API_SPEC.md`.
3. **SQLAlchemy 2.x Pagination Warnings (Medium Priority — Stage 2):**
   - `14` `SADeprecationWarning`s occur during `pytest` because `db.session.query(...).paginate(...)` is used instead of `db.paginate(db.select(...))`.
4. **Web Breakdown Request Wizard (High Priority — Stage 3/4):**
   - Currently 4 steps (`Vehicle`, `Service & Location`, `Issue & Photo`, `Review`); Part 4.5 requires **5 distinct steps** (`1. Vehicle`, `2. Breakdown Category`, `3. Location & Landmark` with live real-DB provider preview, `4. Problem Description & Optional Photo`, `5. Review & Submit`).
5. **Web Quotation Builder (High Priority — Stage 3/4):**
   - `backend/app/templates/provider/job_detail.html` currently has only `Amount (INR)` and `Notes`. Part 4.9 requires **Service description**, **Labour charge**, **Parts charge**, **Additional charges**, **Total amount** (auto-calculated in INR -> integer paise), and **Notes**.
6. **Flutter Verification Blocker (Documented — Stage 5/6/9):**
   - Flutter SDK is not installed on this Windows machine; `flutter analyze`, `flutter test`, and `flutter build apk` cannot run locally and must be verified via GitHub Actions `flutter-tests` (`ubuntu-latest`). Static inspection and aligned Dart improvements can still be performed.

---

## 2. Stage-by-Stage Execution Checklist

- [x] **Stage 1 — Project audit and baseline**
  - [x] Inspect repo, docs, backend, web, mobile, CI workflows
  - [x] Verify Python `.venv`, Alembic head (`62fa1c4d2e90`), baseline `pytest` (`59 passed`)
  - [x] Document findings in `IMPLEMENTATION_MASTER_PLAN.md` and `IMPLEMENTATION_PROGRESS.md`
- [x] **Stage 2 — Backend fixes**
  - [x] Remove synthetic `get_demo_indian_shops()` fallback; return real DB-only matches + clear empty-state message
  - [x] Update `docs/openapi.yaml` and regenerate `docs/API_SPEC.md` for `/api/v1/providers/match-preview`
  - [x] Migrate legacy `.paginate()` calls to `db.paginate(db.select(...))` to eliminate `SADeprecationWarning`s
  - [x] Verify privacy, auth, concurrency, and regression tests
- [x] **Stage 3 & Stage 4 — Web functionality & UI/UX redesign**
  - [x] Upgrade `request_wizard.html` to the 5-step guided flow (Vehicle -> Category -> Location & Landmark -> Issue & Photo + real nearby provider preview -> Review & Submit)
  - [x] Upgrade `provider/job_detail.html` Quotation Builder with itemized Service Description, Labour, Parts, Additional Charges, auto-calculated Total (INR), and Notes
  - [x] Audit `landing.html`, dashboards, and `request_detail.html` for dead buttons, `alert()` usage, and responsive polish
- [ ] **Stage 5 & Stage 6 — Android functionality & UI/UX alignment** *(Statically audited; `flutter analyze`/`flutter test`/APK build blocked locally without Flutter SDK — run via CI `flutter-tests`)*
- [x] **Stage 7 — Cross-platform synchronization**
  - [x] Verify `test_stage9_cross_platform_sync.py` and web/API contract parity
- [x] **Stage 8 — Security and performance**
  - [x] Verify pre-acceptance privacy serializers, CSRF, rate limits, upload EXIF stripping, security headers, and PWA static-only caching
- [x] **Stage 9 — Final QA and deployment readiness**
  - [x] Run full `pytest` suite (`59 passed`), verify `docs/` accuracy, update `IMPLEMENTATION_PROGRESS.md`, and report exact verified vs. externally blocked items
