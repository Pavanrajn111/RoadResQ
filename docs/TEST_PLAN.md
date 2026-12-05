# RoadResQ Test Plan (Skeleton)

> Detailed test cases and requirement-to-test traceability matrix will be finalised in Stage 10.

## Test Layers
1. **Stage 0 Smoke Tests:** App factory, `/health`, `/api/v1/health`, standard error envelope, SQLite `PRAGMA foreign_keys=ON`.
2. **Unit Tests (Stages 1–6):** Validators, PIN format, matching rules, all allowed/forbidden `StatusMachine` transitions, quotation rules, review eligibility, lazy timeout expiry, idempotency hashing.
3. **Integration Tests (Stages 1–6):** All 15 scenarios in Blueprint §18.4 plus concurrency (two providers accepting same request, one provider exceeding `max_active_jobs`), rejection & re-selection, timed-out provider exclusion, idempotency replay/conflict, refresh-token reuse family revocation, and upload security.
4. **Mobile & Cross-Platform Tests (Stages 7–9):** Flutter unit/widget tests, offline retry, web-to-mobile & mobile-to-web sync.
