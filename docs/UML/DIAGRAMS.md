# RoadResQ — UML Diagrams (Mermaid)

---

## 1. Use Case Diagram

```mermaid
flowchart LR
  Customer(["Customer"])
  Provider(["Service Provider"])
  Admin(["Administrator"])

  subgraph RoadResQ["RoadResQ Platform"]
    UC1["Manage Vehicles"]
    UC2["Submit Breakdown Request"]
    UC3["View Matches & Select Provider"]
    UC4["Accept / Reject Offer"]
    UC5["Submit & Decide Quotation"]
    UC6["Update Job Status"]
    UC7["Submit Review"]
    UC8["Verify Providers & Manage Categories"]
    UC9["Monitor Requests & Audit Log"]
  end

  Customer --> UC1
  Customer --> UC2
  Customer --> UC3
  Customer --> UC5
  Customer --> UC7

  Provider --> UC4
  Provider --> UC5
  Provider --> UC6

  Admin --> UC8
  Admin --> UC9
```

---

## 2. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
  USERS ||--o{ VEHICLES : owns
  USERS ||--o| PROVIDER_PROFILES : has
  USERS ||--o{ BREAKDOWN_REQUESTS : submits
  USERS ||--o{ REFRESH_SESSIONS : holds
  USERS ||--o{ IDEMPOTENCY_RECORDS : scopes
  USERS ||--o{ AUDIT_LOGS : performs

  PROVIDER_PROFILES ||--o{ PROVIDER_SERVICES : offers
  SERVICE_CATEGORIES ||--o{ PROVIDER_SERVICES : categorizes
  PROVIDER_PROFILES ||--o{ PROVIDER_AREAS : covers

  VEHICLES ||--o{ BREAKDOWN_REQUESTS : references
  SERVICE_CATEGORIES ||--o{ BREAKDOWN_REQUESTS : classifies
  BREAKDOWN_REQUESTS ||--o{ PROVIDER_ATTEMPTS : tracks
  PROVIDER_PROFILES ||--o{ PROVIDER_ATTEMPTS : receives
  BREAKDOWN_REQUESTS ||--o{ REQUEST_STATUS_HISTORY : logs
  BREAKDOWN_REQUESTS ||--o{ QUOTATIONS : has
  BREAKDOWN_REQUESTS ||--o| REVIEWS : receives
```

---

## 3. Sequence Diagram — Request, Accept, Quotation & Complete

```mermaid
sequenceDiagram
  actor C as Customer (Web/Android)
  participant API as Flask API / Services
  participant DB as SQLite / PostgreSQL
  actor P as Service Provider

  C->>API: POST /requests (Idempotency-Key)
  API->>DB: Insert BreakdownRequest (PENDING) + IdempotencyRecord
  API-->>C: 201 Created (RRQ-YYYYMMDD-XXXXXX)

  C->>API: GET /requests/{id}/matches
  API-->>C: Eligible providers (estimates + why_matches)

  C->>API: POST /requests/{id}/select-provider
  API->>DB: Insert ProviderAttempt (OFFERED, expires_at=+10m)
  API-->>C: 201 Offer sent

  P->>API: POST /provider/requests/{id}/accept
  API->>DB: BEGIN IMMEDIATE -> Update Request (ACCEPTED), active_job_count+1, Attempt (ACCEPTED), History, Audit
  API-->>P: 200 Accepted

  P->>API: POST /provider/requests/{id}/status (ON_THE_WAY)
  API->>DB: Update Request + RequestStatusHistory
  P->>API: POST /provider/requests/{id}/quotation
  API->>DB: Insert Quotation v1 (PROPOSED)
  C->>API: POST /requests/{id}/quotation/decision (ACCEPT)
  API->>DB: Update Quotation (ACCEPTED)

  P->>API: POST /provider/requests/{id}/status (WORK_STARTED)
  API->>DB: Verify accepted quotation -> Update Request + History
  P->>API: POST /provider/requests/{id}/status (COMPLETED)
  API->>DB: Update Request + History + decrement active_job_count

  C->>API: POST /requests/{id}/review (rating 1-5)
  API->>DB: Insert Review + recompute Provider rating_avg
```

---

## 4. State Diagram — Request StatusMachine

```mermaid
stateDiagram-v2
  [*] --> PENDING: Customer submits request
  PENDING --> ACCEPTED: Provider accepts (atomic capacity check)
  PENDING --> CANCELLED: Customer or Admin cancels

  ACCEPTED --> ON_THE_WAY: Assigned provider updates
  ACCEPTED --> CANCELLED: Provider or Admin cancels (releases capacity)

  ON_THE_WAY --> WORK_STARTED: Provider updates (requires accepted quotation if category requires_quotation)
  WORK_STARTED --> COMPLETED: Provider completes (releases capacity)

  COMPLETED --> [*]
  CANCELLED --> [*]
```
