# RoadResQ Team Responsibilities

> Note: Team roles are documented for project management, presentation, and academic reporting.

## Role Allocation

- **Pavan Raj N — Project Manager and QA/Documentation Lead**
  - OpenAPI (`docs/openapi.yaml`) ownership, requirements, SRS, test plan, and traceability matrix.
  - Sprint tracking, meeting notes, integration/acceptance testing, project report, and demo script coordination.

- **Nikhil K — Backend Lead (Requests and Security)**
  - Authentication (Argon2id, web sessions/CSRF, mobile JWT + `RefreshSession`), rate limiting, and role/ownership checks.
  - Request lifecycle, `StatusMachine`, `RequestStatusHistory`, `ProviderAttempt`, safe concurrent acceptance, and `IdempotencyRecord`.
  - Assists Ram Charan with mobile API integration and backend debugging during Stages 7–9.

- **Karthik Kumar A M — Backend and Data Lead (Providers and Admin)**
  - Database models, Alembic migrations, and fake demo seed data.
  - Provider registration, admin verification queue, `ServiceCategory`, PIN coverage, matching logic, quotations, reviews, and audit log.
  - Assists Ram Charan with mobile API integration and backend debugging during Stages 7–9.

- **Ram Charan N — Frontend and UX Lead**
  - Design system (`#0B1F3A`, `#FF9F1C`, `#F6F8FB`), Jinja2/Bootstrap 5 web templates, breakdown wizard, polling JS, accessibility, and responsive pass.
  - Flutter Android UI leadership (Stages 7–9) supported by Nikhil K and Karthik Kumar A M on API integration and debugging.

## Collaboration Practices
- Reviewed pull requests (at least one PR review per member per week).
- Weekly integration checks and shared testing responsibilities.
