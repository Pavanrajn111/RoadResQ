# RoadResQ — Database Design

**Engine:** SQLite (dev/demo with `PRAGMA foreign_keys=ON`) / PostgreSQL-compatible SQLAlchemy 2.x schema managed via Alembic (`backend/migrations/`).
**Conventions:** Timezone-aware `UTC` timestamps in DB (presented in `IST`), integer `paise` for currency, soft-deactivation (`is_active`) to preserve service history.

---

## Tables & Constraints

| Table | Stage | Key Columns | Constraints & Indexes |
|---|---|---|---|
| `users` | 1 | `id`, `name`, `email`, `phone`, `password_hash`, `role`, `account_status`, `created_at`, `updated_at` | `UNIQUE(email)`, `INDEX(email)`, `CHECK(role IN ('CUSTOMER','PROVIDER','ADMIN'))`, `CHECK(account_status IN ('ACTIVE','SUSPENDED','DEACTIVATED'))` |
| `refresh_sessions` | 1 | `id`, `user_id`, `family_id`, `token_hash`, `expires_at`, `revoked_at`, `replaced_by_id`, `created_at` | `FK(user_id -> users.id CASCADE)`, `UNIQUE(token_hash)`, `INDEX(user_id)`, `INDEX(family_id)` |
| `service_categories` | 2 | `id`, `name`, `description`, `requires_quotation`, `is_active`, `created_at` | `UNIQUE(name)` |
| `provider_profiles` | 2 | `id`, `user_id`, `business_name`, `address`, `verification_status`, `availability_status`, `active_job_count`, `max_active_jobs`, `rating_avg`, `rating_count`, `verification_note` | `UNIQUE(user_id)`, `FK(user_id -> users.id CASCADE)`, `CHECK(active_job_count >= 0)`, `CHECK(max_active_jobs >= 1)`, `INDEX(verification_status)`, `INDEX(availability_status)` |
| `provider_services` | 2 | `id`, `provider_id`, `category_id`, `indicative_min_price`, `indicative_max_price`, `is_active` | `UNIQUE(provider_id, category_id)`, `CHECK(indicative_min_price >= 0)`, `CHECK(indicative_max_price >= indicative_min_price)` |
| `provider_areas` | 2 | `id`, `provider_id`, `pin_code`, `locality`, `is_active` | `UNIQUE(provider_id, pin_code)`, `INDEX(pin_code)` |
| `audit_logs` | 2 | `id`, `actor_user_id`, `action`, `entity_type`, `entity_id`, `metadata_json`, `created_at` | `FK(actor_user_id -> users.id RESTRICT)`, `INDEX(actor_user_id)`, `INDEX(action)`, `INDEX(created_at)` |
| `customer_profiles` | 3 | `id`, `user_id`, `preferred_area`, `created_at`, `updated_at` | `UNIQUE(user_id)`, `FK(user_id -> users.id CASCADE)` |
| `vehicles` | 3 | `id`, `customer_id`, `vehicle_type`, `make`, `model`, `registration_number`, `is_active`, `created_at` | `FK(customer_id -> users.id CASCADE)`, `CHECK(vehicle_type IN ('TWO_WHEELER','FOUR_WHEELER'))`, `INDEX(customer_id)` |
| `breakdown_requests` | 3 | `id`, `reference_number`, `customer_id`, `vehicle_id`, `category_id`, `pin_code`, `locality`, `landmark`, `description`, `photo_path`, `assigned_provider_id`, `status`, `created_at`, `updated_at` | `UNIQUE(reference_number)`, `CHECK(status IN ('PENDING','ACCEPTED','ON_THE_WAY','WORK_STARTED','COMPLETED','CANCELLED'))`, indexes on `customer_id`, `assigned_provider_id`, `status`, `pin_code`, `reference_number` |
| `idempotency_records` | 3 | `id`, `user_id`, `operation`, `idempotency_key`, `request_hash`, `response_status`, `response_body`, `created_at`, `expires_at` | `UNIQUE(user_id, operation, idempotency_key)`, `INDEX(user_id)` |
| `provider_attempts` | 4 | `id`, `request_id`, `provider_id`, `outcome`, `offered_at`, `expires_at`, `responded_at`, `rejection_reason` | `UNIQUE(request_id, provider_id)`, `CHECK(outcome IN ('OFFERED','ACCEPTED','REJECTED','NO_RESPONSE','CANCELLED'))`, indexes on `request_id`, `provider_id`, `outcome` |
| `request_status_history` | 4 | `id`, `request_id`, `old_status`, `new_status`, `actor_user_id`, `note`, `created_at` | `FK(request_id -> breakdown_requests.id CASCADE)`, `INDEX(request_id)` |
| `quotations` | 5 | `id`, `request_id`, `provider_id`, `version`, `amount`, `currency`, `notes`, `status`, `created_at`, `decided_at` | `CHECK(amount >= 0)`, `CHECK(status IN ('PROPOSED','ACCEPTED','DECLINED','SUPERSEDED'))`, indexes on `request_id`, `provider_id` |
| `reviews` | 5 | `id`, `request_id`, `customer_id`, `provider_id`, `rating`, `comment`, `created_at` | `UNIQUE(request_id)`, `CHECK(rating >= 1 AND rating <= 5)`, indexes on `customer_id`, `provider_id` |
