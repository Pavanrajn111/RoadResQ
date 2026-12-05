# RoadResQ Decisions Log

| ID | Date | Topic | Decision & Rationale | Status |
|---|---|---|---|---|
| DEC-001 | 2026-12-05 | Source of Truth | `RoadResQ Complete Web and Mobile Application Project Blueprint` (Version 2.0, 5 Dec 2026, 17 pages) provided by user. Where the prompt refines the Blueprint (e.g., `ProviderAttempt`, `IdempotencyRecord`, `RefreshSession`, `REJECTED` not terminal), the prompt takes precedence. | Confirmed |
| DEC-002 | 2026-12-05 | Python Version | Local machine runs Python 3.11.9 (`flutter` not yet on `PATH`). CI targets Python 3.12; all backend code is written to remain compatible with Python 3.11 and 3.12. | Active |
| DEC-003 | 2026-12-05 | Request Terminal Statuses | Overall request lifecycle is `PENDING -> ACCEPTED -> ON_THE_WAY -> WORK_STARTED -> COMPLETED`, plus `CANCELLED`. `REJECTED` is **not** a terminal status for the entire request; provider rejections are recorded in `ProviderAttempt` while the request stays `PENDING` for re-selection. | Confirmed |
| DEC-004 | 2026-12-05 | ProviderAttempt Outcomes | Initial outcome is `OFFERED`, transitioning to `ACCEPTED`, `REJECTED`, `NO_RESPONSE`, or `CANCELLED`. | Confirmed |
| DEC-005 | 2026-12-05 | Active Job Count | Store `active_job_count` and `max_active_jobs` (default 1) on `ProviderProfile` and update transactionally (`BEGIN IMMEDIATE` on SQLite; row/conditional locking on PostgreSQL), backed by consistency tests. | Confirmed |
| DEC-006 | 2026-12-05 | Error Codes 403 vs 404 | Return `404` for unauthorized resource-ownership access (prevents ID enumeration) and `403` for general role/permission failures. | Confirmed |
| DEC-007 | 2026-12-05 | PWA Scope at Stage 0 | `manifest.webmanifest` is linked from `base.html` as PWA preparation only; RoadResQ is not claimed as a full/offline PWA until a service worker is implemented and tested. | Confirmed |
| DEC-008 | 2026-12-05 | Flutter Local SDK | Flutter SDK is not installed on the local development machine; `mobile/` is structured with explicit `fromJson`/`toJson` OpenAPI-aligned models and verified via GitHub Actions `flutter-tests` CI job. | Active |
