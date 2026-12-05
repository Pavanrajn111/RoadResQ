# RoadResQ Requirements (Skeleton)

> Source of truth: *RoadResQ Complete Web and Mobile Application Project Blueprint (v2.0)* and approved technical refinements.
> Detailed SRS and traceability matrix will be completed in Stage 10.

## Scope Summary (P0)
- **Roles:** Customer, Service Provider, Administrator (web only for Admin).
- **Non-emergency disclaimer:** Displayed on web onboarding and mobile first screen. No live GPS, no guaranteed ETA, no online payments.
- **Functional groups:** Authentication (`FR-AUTH-01..05`), Customer & Vehicle (`FR-CUS-01`, `FR-VEH-01..04`), Provider (`FR-PRO-01..06`), Breakdown Request (`FR-REQ-01..09` + re-selection), Matching & Response (`FR-MAT-01..04`, `FR-RES-01..04`), Quotation/Status/History (`FR-Q-01..03`, `FR-STAT-01..04`, `FR-SUM-01..02`), Reviews & Admin (`FR-REV-01..02`, `FR-ADM-01..04`).
- **Non-functional:** Argon2id, CSRF, rate limiting, parameterised queries, Pillow image validation/EXIF stripping, UTC storage / IST display, integer paise currency, WCAG-friendly status indicators (text + icon).
