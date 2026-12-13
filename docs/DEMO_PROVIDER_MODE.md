# RoadResQ — Demo Provider Mode Guide

## 1. What Demo Provider Mode Does
**Demo Provider Mode** (`DEMO_PROVIDER_MODE`) provides a controlled, database-backed fallback when a customer searches or submits a breakdown request for a location (PIN code / locality) that has **no eligible real providers** registered.

- **Priority 1 (Real Providers):** Always queries genuine `APPROVED`, `AVAILABLE`, non-demo providers (`ProviderProfile.is_demo = False`) first. Real providers are never replaced or mixed with demo providers.
- **Priority 2 (Demo Fallback):** When `DEMO_PROVIDER_MODE=true` and zero real providers match, RoadResQ returns **6 deterministic sample mechanic shops** backed by real `is_demo = True` provider accounts in the database.
- **Priority 3 (Genuine Empty State):** When `DEMO_PROVIDER_MODE=false` (the default), uncovered PIN codes show the standard empty state with no fictional shops.

---

## 2. Enabling & Disabling `DEMO_PROVIDER_MODE`

### Local Development / Demonstration (PowerShell)
```powershell
$env:DEMO_PROVIDER_MODE = "true"
cd backend
.\.venv\Scripts\python.exe run.py
```
To disable it:
```powershell
$env:DEMO_PROVIDER_MODE = "false"
```

### Production / Controlled Demo Deployment Guard
- `DEMO_PROVIDER_MODE` defaults to `false`.
- In `FLASK_ENV=production`, startup **refuses to boot** (`RuntimeError`) if `DEMO_PROVIDER_MODE=true` unless `ALLOW_DEMO_MODE_IN_PRODUCTION=true` is also explicitly set for a dedicated demo deployment.

---

## 3. How Location-Based Demo Data Is Generated
Implemented in `backend/app/services/demo_providers.py`:
- Uses a SHA-256 seed derived from `(pin_code, normalized_locality, category_id)` so results are **stable across page refreshes and wizard steps** (no random flickering).
- Uses the customer's entered `locality`, `pin_code`, and optional `landmark` to build illustrative addresses (without hardcoding a single city and without claiming geocoding or physical verification).
- Generates 6 distinct fictional shop profiles with varied INR indicative prices, demo ratings (`4.3`–`4.8`), demo review counts, experience labels, availability (`Available (Demo)`), and explicitly labelled **Sample Demo Reviews** (never inserted into the real `reviews` table).
- Always displays the banner:
  > *DEMO MODE — These mechanic shops, addresses, ratings and reviews are fictional sample data for demonstration. They are not verified real businesses.*

---

## 4. How Demo Providers Participate in the Full Request Lifecycle
`ensure_demo_providers()` idempotently provisions 6 `ProviderProfile(is_demo=True)` records linked to `User` accounts (`demo-provider-1@roadresq.demo` through `demo-provider-6@roadresq.demo`) and active `ProviderService` rows.
- Every demo shop card uses its real database `provider_id`.
- Selecting a demo shop creates a real `ProviderAttempt`, marks `BreakdownRequest.is_demo = True`, and triggers normal notifications.
- Demo providers can log in, accept/reject requests, submit itemized quotations, transition statuses (`ON_THE_WAY` -> `WORK_STARTED` -> `COMPLETED`), and receive customer reviews.
- Demo requests and demo providers are **excluded** from real provider matching and `get_request_analytics()`, and can be filtered (`Real` / `Demo` / `All`) or reset in `/admin/providers` and `/admin/requests`.

### Safe Demo Provider Login (Local / Demo Environment)
- **Emails:** `demo-provider-1@roadresq.demo` through `demo-provider-6@roadresq.demo`
- **Password:** Set `DEMO_PROVIDER_PASSWORD` in your environment (local dev/test fallback: `DemoProvider!123`; never use in production).

### Resetting Demo Data
- Via Admin Web UI: **Admin -> Providers -> Reset Demo Data**
- Via CLI:
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe scripts/reset_demo.py
  ```

---

## 5. Limitations
- Demo shop addresses, ratings, and sample review snippets are illustrative fictional data for demonstration only—they are not geocoded, physically verified, or backed by real customer reviews.
- RoadResQ does not provide live GPS tracking, guaranteed ETAs, or online payments.
