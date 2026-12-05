# RoadResQ Database Design (Skeleton)

> Tables are introduced incrementally via Alembic migrations alongside the stage that implements each feature.
> No domain tables are created in Stage 0.

## Global Conventions
- **Primary keys:** Integer IDs.
- **Currency:** Integer `paise` (INR), non-negative `CHECK` constraints.
- **Timestamps:** Timezone-aware `UTC` in database; converted to `IST (Asia/Kolkata)` in presentation only.
- **SQLite integrity:** `PRAGMA foreign_keys=ON` enforced on every connection.
- **PostgreSQL compatibility:** Standard SQLAlchemy 2.x types and portable migrations.
- **Soft deactivation:** Preserve service history; never hard-delete records referenced by history.

## Planned Tables by Stage
- **Stage 1:** `users`, `refresh_sessions`
- **Stage 2:** `provider_profiles`, `service_categories`, `provider_services`, `provider_areas`, `audit_logs`
- **Stage 3:** `customer_profiles`, `vehicles`, `breakdown_requests`, `idempotency_records`
- **Stage 4:** `provider_attempts`
- **Stage 5:** `request_status_history`, `quotations`, `reviews`
