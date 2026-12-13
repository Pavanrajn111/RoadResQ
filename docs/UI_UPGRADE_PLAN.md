# RoadResQ — Complete Web & Android UI/UX Upgrade Plan (Stages U1–U9)

**Status:** Original U1–U9 plan plus a current implementation/release-readiness audit.
**Important:** The initial checklist below records the earlier UI-stage scope; checked boxes do not imply that every subsequently requested reliability or product feature is release-ready.

---

## 1. Existing Implementation Review

The inventory and gap lists in Sections 1.1–1.3 are retained as the initial pre-upgrade snapshot, not as a claim about the current worktree. Use Section 5 for the later feature and validation audit.

### 1.1 Backend (`backend/app/`)
- **Working Services:** `auth_service.py` (Argon2id, 15m JWT, rotating `RefreshSession` with family revocation), `authz.py` (`require_role`, `require_owner_or_assigned`), `csrf.py`, `providers.py`, `availability.py`, `audit.py`, `requests_service.py`, `uploads.py` (Pillow decode/re-encode/EXIF strip), `idempotency.py`, `matching.py` (deterministic), `attempts.py` (`BEGIN IMMEDIATE` + lazy 10m `NO_RESPONSE` expiry), `status_machine.py`, `quotations.py`, `reviews.py`, `validators.py`.
- **Database:** 15 tables across 5 Alembic migrations (`users`, `refresh_sessions`, `service_categories`, `provider_profiles`, `provider_services`, `provider_areas`, `audit_logs`, `customer_profiles`, `vehicles`, `breakdown_requests`, `idempotency_records`, `provider_attempts`, `request_status_history`, `quotations`, `reviews`).
- **Gaps / Required Corrections:**
  - **Privacy enforcement before acceptance:** Currently `BreakdownRequest.to_dict()` and `provider_requests` do not explicitly gate customer/provider contact details by acceptance status; backend must ensure providers see only category, vehicle, area, description, and photo before `ACCEPTED`, and customers see provider contact details only after `ACCEPTED`.
  - **In-app notifications (U6):** `Notification` model, migration, service, and `/api/v1/notifications` endpoints are not yet built.
  - **Minimal additive admin endpoints (U7):** Admin user listing, admin provider listing (beyond pending), search/filter query params, and CSV export are not yet exposed.

### 1.2 Web Application (`backend/app/templates/`, `backend/app/static/`, `backend/app/routes/web.py`)
- **Working Screens:** Landing (`base.html`), `/login`, `/register`, `/help`, `/customer/dashboard`, `/customer/vehicles`, `/customer/request/new`, `/customer/requests`, `/customer/requests/<id>` (with polling), `/provider/dashboard`, `/provider/services`, `/provider/requests`, `/admin/dashboard`, `/admin/verification`, `/admin/categories`, `/admin/requests`, `/admin/audit`.
- **Incomplete / Missing UI Elements:**
  - Bootstrap 5 is loaded from `cdn.jsdelivr.net` instead of self-hosted `backend/app/static/vendor/`.
  - No Bootstrap Icons or self-hosted readable font; no light/dark mode toggle or theme persistence.
  - Large repeated safety banner on every page instead of a compact safety strip + details modal (while keeping full notice on public/help pages).
  - No reusable Jinja component macros (`status_chip`, `request_timeline`, `provider_card`, `stat_tile`, `empty_state`, `page_header`, `skeleton`, `form_field`, `confirm_modal`, `toast`).
  - No `/dev/styleguide` route for design system inspection in development.
  - Landing page is a minimal card; missing hero, "How it works", category cards, provider info page, FAQ accordion.
  - Breakdown wizard is a single flat form rather than a visually guided multi-step wizard with common problem suggestions, photo preview, and review step.
  - Missing provider comparison (up to 2 providers), customer profile page, provider profile/reviews/completed jobs pages, admin user/provider management, and web notification bell/page.
  - No offline fallback page or minimal static-asset service worker (U9).

### 1.3 Android Application (`mobile/lib/`)
- **Working Foundation:** `ApiClient` with `Dio` + single-flight `Completer` token refresh, `TokenStorage` (`flutter_secure_storage`), `GoRouter`, `CustomerRepository`, `ProviderRepository`, `AuthRepository`, `SafetyNoticeCard`, `StatusBadge`, `OnboardingScreen`, `LoginScreen`, `RegisterScreen`, `CustomerHomeScreen`, `VehicleListScreen`, `BreakdownWizardScreen`, `RequestDetailScreen`, `ProviderHomeScreen`, `ProviderRequestsScreen`, `ProviderServicesAreasScreen`.
- **Incomplete / Missing Mobile Elements:**
  - Light mode only (no dark mode `ThemeData`), no bottom navigation bar for Customer (`Home | Requests | Vehicles | Profile`) and Provider (`Home | Requests | Services | Profile`).
  - Missing profile screens, provider comparison, visual status timeline, skeleton loaders, offline indicator, and notification bell/screen.

---

## 2. Proposed Stage-Wise Upgrade Plan (U1–U9)

- **U1 – Design System and Base Layout:** Self-host Bootstrap 5.3.3 + Bootstrap Icons under `backend/app/static/vendor/`, token-based CSS (light + dark mode), shared JS helpers (theme persistence, toasts, confirm modal, loading buttons), central status label/icon mapping & currency formatting helpers, rebuilt `base.html` (role-aware nav, active indicators, profile menu, theme toggle, compact safety strip + modal, footer), reusable Jinja macros under `templates/components/`, and `/dev/styleguide` (dev-only).
- **U2 – Public Pages, Auth & Help:** Professional landing page (hero, CTAs, how it works, dynamic `ServiceCategory` cards, what RoadResQ does/doesn't do, FAQ accordion, safety notice), `/providers/info` page, improved login/register (password visibility, inline validation), searchable `/help` FAQ, custom 403/404/500 error pages.
- **U3 – Customer Web Experience:** Redesigned dashboard, multi-step guided breakdown wizard (preserving data, common problem chips, photo preview), provider selection & side-by-side comparison (up to 2), waiting state with response deadline, visual timeline, history filters, completion summary, review submission, vehicle management (edit/deactivate/default indicator), customer profile.
- **U4 – Provider Web Experience:** Redesigned dashboard, prominent next-action card for active job, accept/reject confirmation modals, verification banners, incoming/active/completed job tabs, quotation builder, services & PIN area cards, reviews/performance, provider profile, strict pre-acceptance privacy.
- **U5 – Admin Web Experience:** Redesigned dashboard with real stats, verification detail panel + rejection reason, user management & suspend/reactivate, provider management, request monitor with search/filters/pagination, category management, audit log, CSV export, responsive table-to-card views.
- **U6 – In-App Notifications:** `Notification` model + Alembic migration, transactional `notifications` service, `/api/v1/notifications` endpoints (list, unread-count, mark-read, mark-all-read), web bell + `/notifications` page, Flutter notification bell & screen.
- **U7 – Minimal Backend Additions:** Additive privacy-safe serializers, admin user/provider listing + search/filters, customer emergency-contact field, updated `docs/openapi.yaml` & `docs/API_SPEC.md`, tests.
- **U8 – Flutter Android Upgrade:** Light/dark Material 3 `ThemeData`, bottom navigation for Customer & Provider, shared status chips/skeletons/empty/error states, guided wizard, provider comparison, visual timeline, profile & notification screens, widget tests.
- **U9 – Accessibility, PWA, Performance & Final QA:** Contrast & keyboard-only audit, 360px/768px/desktop check, PWA icons + offline fallback + minimal static-only service worker, zero runtime CDN check, final docs & checklist.

---

## 3. Assumptions & Unresolved Decisions
1. **Self-hosted assets:** Bootstrap 5.3.3 CSS/JS and Bootstrap Icons 1.11.3 will be downloaded and committed under `backend/app/static/vendor/` so the web app works with zero external CDN requests.
2. **Local Flutter SDK:** Not installed on this machine; Flutter code is verified statically and via GitHub Actions `flutter-tests` on `ubuntu-latest`.
3. **Privacy enforcement:** Pre-acceptance customer name/phone concealment and pre-acceptance provider phone concealment will be enforced in backend serializers/DTOs as well as templates.

---

## 4. Original Stage-Wise Checklist

These are historical U1–U9 implementation markers, not deployment sign-off.
- [x] **U1** – Design System, Self-Hosted Vendor Assets, Base Layout, Jinja Components & `/dev/styleguide`
- [x] **U2** – Public Pages, Authentication & Help
- [x] **U3** – Customer Web Experience
- [x] **U4** – Provider Web Experience
- [x] **U5** – Admin Web Experience
- [x] **U6** – In-App Notifications (Backend, Web & Mobile)
- [x] **U7** – Minimal Backend Additions & Privacy Hardening
- [x] **U8** – Flutter Android Upgrade
- [x] **U9** – Accessibility, PWA, Performance & Final QA

## 5. Follow-up Feature and Release Readiness Audit

### Implemented in the current worktree
- Lifecycle cancellation/reassignment releases provider capacity and keeps work-started jobs out of ordinary cancellation.
- Customer and provider web pages poll for changes; Flutter customer/provider request screens poll while foregrounded and refresh on resume.
- Password reset/change flows, provider verification-document handling, complaint intake/admin handling, admin request analytics and reassignment.
- Request form validation/state recovery and image resizing to 4096 px / 5 MB; comparison uses text-safe DOM insertion.
- Responsive web bottom navigation is present for customer/provider roles; the Flutter customer/provider shells also have bottom navigation.
- The customer request form has opt-in browser/device geolocation and approximate PIN/locality lookup. Coordinates are sent to OpenStreetMap Nominatim only after the user taps the button. Public Nominatim is for low-volume demos only; production must use a suitable configured provider.
- Production deployment requirements and migrations are documented; migrations pass against a clean disposable SQLite database, and OpenAPI references validate with `docs/API_SPEC.md` regenerated.

### Not yet release-verified or still outstanding
- **Automated tests:** full backend suite passes: 59 tests; 14 existing SQLAlchemy deprecation warnings remain.
- **Android:** Flutter is not installed in the local environment. The APK workflow is required and configured, but a successful CI release APK has not yet been observed. CI needs the `ROADRESQ_API_BASE_URL` HTTPS repository variable.
- **Mobile interaction:** customer/provider live updates, call/WhatsApp actions, location assist, and password-change controls are implemented but still need Flutter analysis, widget tests, and device validation.
- **Production geocoding:** replace the public demo endpoint with a provider/service that meets production volume, terms, rate limits, and privacy requirements.
- **Localization:** Kannada and Hindi translations are not implemented.
- **Mobile/web scope:** call/WhatsApp actions and provider verification-document upload are supported in both clients; printable bill is currently implemented on web only. Mobile PDF/print bill remains outstanding.
- **Visual QA:** browser click-through, responsive bottom-navigation review, screen-reader/keyboard audit, and Flutter interaction checks still need human/device validation.

Run release verification only after updating this audit to match the actual test and CI results.
