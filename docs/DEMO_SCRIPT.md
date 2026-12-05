# RoadResQ — Academic Demonstration Script

**Coordinator:** Pavan Raj N (PM & QA/Docs Lead)
**Disclaimer to state upfront:** RoadResQ is a coordination prototype, **not** an emergency service; there is no live GPS, guaranteed ETA, or online payment in v1.

---

## 1. Pre-Demo Reset & Seed
```powershell
cd backend
.\.venv\Scripts\python.exe scripts/reset_db.py
.\.venv\Scripts\python.exe scripts/seed.py
.\.venv\Scripts\python.exe run.py
```

### Seeded Demo Accounts (Fake Data Only)
| Role | Email | Password | Notes |
|---|---|---|---|
| Customer 1 | `customer@roadresq.demo` | `DemoPass123!` | Has Honda Activa (`KA01AB1234`) & Maruti Baleno (`KA03CD5678`) |
| Provider 1 | `provider@roadresq.demo` | `DemoPass123!` | `Indiranagar Auto Aid` (Approved, Available, PINs `560038`, `560001`) |
| Provider 2 | `koramangala.provider@roadresq.demo` | `DemoPass123!` | `Koramangala Rescue Works` (Approved, Available, PINs `560034`, `560011`, `560038`) |
| Pending Provider | `pending.provider@roadresq.demo` | `DemoPass123!` | `Jayanagar Pending Garage` (`PENDING_VERIFICATION`) |
| Admin | `admin@roadresq.demo` | `DemoPass123!` | Web-only Admin portal |

---

## 2. Live Walkthrough (3 Browser Profiles / Android Emulator)
1. **Landing & Safety Notice:** Open `http://127.0.0.1:5000/` — show non-emergency disclaimer and service categories.
2. **Admin Verification (Profile 1):** Sign in as `admin@roadresq.demo` -> **Verification** -> Approve `Jayanagar Pending Garage` -> Show **Audit** log entry (IST timestamp).
3. **Customer Request (Profile 2 or Android):** Sign in as `customer@roadresq.demo` -> **Request Help** -> Select `Maruti Baleno`, category `Mechanic` (`requires_quotation=True`), PIN `560038`, attach optional photo -> Submit -> Note `RRQ-...` reference number.
4. **Matching & Rejection Recovery:** Choose `Indiranagar Auto Aid` -> Provider 1 (`provider@roadresq.demo`, Profile 3) clicks **Reject** with reason -> Customer refreshes/polls, sees request is still `PENDING`, Provider 1 excluded, selects another provider (or re-demonstrates with `Puncture Repair` / `Koramangala Rescue Works`).
5. **Accept -> Quotation -> Complete -> Review:**
   - Provider clicks **Accept Request** -> `active_job_count` becomes `1` (`BUSY`).
   - Provider marks **On The Way**.
   - Show `WORK_STARTED` is blocked until quotation is accepted; Provider submits quotation -> Customer clicks **Accept Quotation**.
   - Provider marks **Work Started** -> **Completed** (`active_job_count` returns to `0`, `AVAILABLE`).
   - Customer submits 5-star review and views service summary.
