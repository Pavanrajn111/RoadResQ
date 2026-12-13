# RoadResQ — Test Plan & Traceability Matrix

**Backend Test Suite:** `backend/tests/` (`pytest`, 64 automated tests passing, 0 warnings)
**Mobile Test Suite:** `mobile/test/` (`flutter test`, 5 test files; executed in GitHub Actions CI)

---

## 1. Test Execution Commands
- **Backend:** `cd backend && .\.venv\Scripts\python.exe -m pytest`
- **Mobile (CI / Local with Flutter SDK):** `cd mobile && flutter test`

---

## 2. Requirement-to-Test Traceability Matrix

| Requirement / Scenario | Description | Test File & Function |
|---|---|---|
| `FR-AUTH-01..03` | Registration, Argon2id hashing, unique email, no admin self-register | `test_stage1_auth.py::test_argon2id_hash_and_verify`, `test_api_register_duplicate_email_and_role_rejection` |
| `FR-AUTH-04..05` | Role & ownership checks (403 vs 404), web CSRF, rate limiting | `test_stage1_auth.py::test_require_owner_or_assigned_returns_404_for_unauthorized`, `test_web_login_and_role_restrictions`, `test_web_csrf_enforced_when_enabled`, `test_login_rate_limiting_returns_429` |
| Mobile Token Security | Refresh token rotation & reuse family revocation | `test_stage1_auth.py::test_refresh_token_rotation_and_reuse_revokes_family`, `test_api_logout_revokes_refresh_token` |
| `FR-PRO-01..05`, `FR-ADM-01..03` | Provider onboarding, admin verification, categories, PINs, availability, audit | `test_stage2_providers_admin.py::test_pin_code_validator`, `test_provider_service_paise_validator`, `test_provider_service_check_constraint_enforced`, `test_provider_onboarding_verification_services_areas_and_audit` |
| Scenario #1 (`FR-VEH-04`) | Customer cannot request assistance for another customer's vehicle | `test_stage3_requests_uploads.py::test_customer_cannot_request_for_other_customers_vehicle` |
| Scenarios #2, #3, #4 (`FR-MAT-01..04`) | Unverified, wrong-PIN, and busy providers excluded; deterministic sort | `test_stage4_matching_concurrency.py::test_matching_filters_ineligible_and_sorts_by_price` |
| Scenario #5 | Provider cannot accept another provider's offer | `test_stage4_matching_concurrency.py::test_rejection_keeps_pending_and_timeout_excludes_from_reselection` |
| Scenario #6 & Concurrency | Two concurrent accepts respect `max_active_jobs` (`BEGIN IMMEDIATE`) | `test_stage4_matching_concurrency.py::test_concurrent_acceptance_respects_max_active_jobs` |
| Rejection & Lazy Timeout | Rejection keeps `PENDING`; `NO_RESPONSE` excludes from re-selection | `test_stage4_matching_concurrency.py::test_rejection_keeps_pending_and_timeout_excludes_from_reselection` |
| Scenarios #7, #8 (`FR-STAT-01..04`) | Illegal status jump rejected; customer cannot mark completed or cancel after accept | `test_stage5_lifecycle_quotations_reviews.py::test_full_quotation_status_machine_summary_and_review_flow` |
| `FR-Q-01..03` | Versioned quotations (`SUPERSEDED`), `WORK_STARTED` blocked until accepted | `test_stage5_lifecycle_quotations_reviews.py::test_full_quotation_status_machine_summary_and_review_flow` |
| Scenarios #9, #10 (`FR-REV-01..02`) | Cannot review before `COMPLETED`; duplicate review rejected | `test_stage5_lifecycle_quotations_reviews.py::test_full_quotation_status_machine_summary_and_review_flow` |
| Scenario #11 | Oversized/invalid photo rejected; EXIF stripped | `test_stage3_requests_uploads.py::test_photo_upload_validation_exif_strip_and_authorization` |
| Scenario #12 | Customer cannot open another customer's request or photo (404) | `test_stage3_requests_uploads.py::test_photo_upload_validation_exif_strip_and_authorization` |
| Scenarios #13, #14 | Web-created request appears in mobile; mobile updates sync to web | `test_stage9_cross_platform_sync.py::test_web_created_request_appears_in_mobile_and_mobile_updates_sync_to_web` |
| Scenario #15 & Idempotency | Offline retry / repeated `Idempotency-Key` creates no duplicate; 409 on mismatch | `test_stage3_requests_uploads.py::test_idempotency_replay_and_conflict_on_request_creation`, `test_stage9_cross_platform_sync.py::test_offline_retry_does_not_create_duplicate_requests`, `mobile/test/stage9_sync_retry_test.dart` |
| Security, A11y & DB | Security headers, skip link, IST filter, FK pragma, seed, prod reset guard | `test_smoke.py::test_sqlite_foreign_keys_pragma_is_enabled`, `test_stage6_hardening_e2e.py::*` |
| Mobile UI & Models | OpenAPI model parsing, `ApiException`, `SafetyNoticeCard`, `StatusBadge` | `mobile/test/api_error_and_models_test.dart`, `mobile/test/stage8_flows_test.dart`, `mobile/test/u6_notifications_test.dart`, `mobile/test/u8_ui_upgrade_test.dart` |
| Web UI, PWA & Notifications | Design system, public/help, customer/provider/admin web, notifications, PWA | `test_u1_design_system.py`, `test_u2_public_auth_help.py`, `test_u3_customer_web.py`, `test_u4_provider_web.py`, `test_u5_admin_web.py`, `test_u6_notifications.py`, `test_u7_backend_additions.py`, `test_u9_pwa_accessibility.py` |
| Deep Audit Regressions | Matching exclusions, itemized decimal quotations, reviews, pre-acceptance privacy, complaint/request notifications | `test_final_audit_regressions.py::test_matching_edge_cases_and_real_empty_behavior`, `test_final_audit_regressions.py::test_quotations_reviews_privacy_and_complaint_notifications` |
| Demo Provider Mode | Hybrid matching priority, stable location generation, production guard, full demo lifecycle, analytics isolation, reset | `test_demo_providers.py::test_production_rejects_unapproved_demo_provider_mode`, `test_demo_providers.py::test_hybrid_matching_priority_stability_and_disabled_mode`, `test_demo_providers.py::test_full_demo_provider_end_to_end_workflow_and_isolation` |
