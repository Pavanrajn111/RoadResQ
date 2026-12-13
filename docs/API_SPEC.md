# RoadResQ API (v0.3.0)

> Generated automatically from `docs/openapi.yaml` by `backend/scripts/gen_api_docs.py`. Do not edit manually.

Shared REST API for the RoadResQ Web and Android clients. Updated before implementing each endpoint group. Note: RoadResQ is not an emergency service and provides no live GPS, guaranteed ETA, or online payments in v1.

## Base URLs
- `/api/v1` — API v1 base path

## Endpoints

### `GET /health`
- **Summary:** API health check
- **Tag:** System | **Operation ID:** `getApiHealth` | **Auth:** Public / Optional
- **Responses:**
  - `200`: Service is healthy (`HealthResponse`)

### `POST /auth/register`
- **Summary:** Register a new customer or provider user
- **Tag:** Auth | **Operation ID:** `registerUser` | **Auth:** Public / Optional
- **Request Body:** `RegisterRequest`
- **Responses:**
  - `201`: User registered (`AuthResponse`)
  - `409`: Email already registered (`ErrorResponse`)
  - `422`: Validation error (`ErrorResponse`)

### `POST /auth/login`
- **Summary:** Sign in and receive access and refresh tokens
- **Tag:** Auth | **Operation ID:** `loginUser` | **Auth:** Public / Optional
- **Request Body:** `LoginRequest`
- **Responses:**
  - `200`: Login successful (`AuthResponse`)
  - `401`: Invalid credentials or inactive account (`ErrorResponse`)
  - `429`: Too many login attempts (`ErrorResponse`)

### `POST /auth/forgot-password`
- **Summary:** Send a time-limited, single-use password reset link by email
- **Tag:** Auth | **Operation ID:** `requestPasswordReset` | **Auth:** Public / Optional
- **Request Body:** `object`
- **Responses:**
  - `200`: Generic response that does not disclose account existence (`MessageResponse`)
  - `503`: Email delivery is not configured or unavailable (`ErrorResponse`)

### `POST /auth/reset-password`
- **Summary:** Consume a single-use password reset token
- **Tag:** Auth | **Operation ID:** `resetPassword` | **Auth:** Public / Optional
- **Request Body:** `object`
- **Responses:**
  - `200`: Password updated and all previous sessions invalidated (`MessageResponse`)
  - `400`: Reset token invalid, expired, or already used (`ErrorResponse`)

### `POST /auth/change-password`
- **Summary:** Change the authenticated user's password
- **Tag:** Auth | **Operation ID:** `changePassword` | **Auth:** Required
- **Request Body:** `object`
- **Responses:**
  - `200`: Password updated and previous sessions invalidated (`MessageResponse`)
  - `422`: Current password or new password is invalid (`ErrorResponse`)

### `POST /auth/refresh`
- **Summary:** Rotate refresh token and issue a new access token
- **Tag:** Auth | **Operation ID:** `refreshToken` | **Auth:** Public / Optional
- **Request Body:** `RefreshRequest`
- **Responses:**
  - `200`: Token rotated (`AuthResponse`)
  - `401`: Invalid, expired, or reused refresh token (`ErrorResponse`)

### `POST /auth/logout`
- **Summary:** Revoke refresh session and sign out
- **Tag:** Auth | **Operation ID:** `logoutUser` | **Auth:** Public / Optional
- **Request Body:** `RefreshRequest`
- **Responses:**
  - `200`: Logged out (`MessageResponse`)

### `GET /auth/me`
- **Summary:** Get the currently authenticated user
- **Tag:** Auth | **Operation ID:** `getCurrentUser` | **Auth:** Required
- **Responses:**
  - `200`: Authenticated user details (`UserSchema`)
  - `401`: Authentication required (`ErrorResponse`)

### `GET /categories`
- **Summary:** List active service categories (paginated)
- **Tag:** Categories | **Operation ID:** `listCategories` | **Auth:** Public / Optional
- **Parameters:**
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Paginated list of active service categories (`CategoryListResponse`)

### `POST /providers/register`
- **Summary:** Submit provider business profile for admin verification
- **Tag:** Providers | **Operation ID:** `registerProviderProfile` | **Auth:** Required
- **Request Body:** `ProviderProfileRequest`
- **Responses:**
  - `201`: Provider profile submitted (PENDING_VERIFICATION) (`ProviderProfileSchema`)
  - `403`: Requires PROVIDER role (`ErrorResponse`)
  - `409`: Provider profile already exists (`ErrorResponse`)

### `GET /providers/me`
- **Summary:** Get authenticated provider's profile
- **Tag:** Providers | **Operation ID:** `getMyProviderProfile` | **Auth:** Required
- **Responses:**
  - `200`: Provider profile (`ProviderProfileSchema`)
  - `404`: Provider profile not submitted yet (`ErrorResponse`)

### `PUT /providers/me`
- **Summary:** Update authenticated provider's business details
- **Tag:** Providers | **Operation ID:** `updateMyProviderProfile` | **Auth:** Required
- **Request Body:** `ProviderProfileRequest`
- **Responses:**
  - `200`: Updated provider profile (`ProviderProfileSchema`)

### `PUT /providers/me/availability`
- **Summary:** Set provider availability (AVAILABLE or OFFLINE)
- **Tag:** Providers | **Operation ID:** `updateProviderAvailability` | **Auth:** Required
- **Request Body:** `AvailabilityRequest`
- **Responses:**
  - `200`: Updated provider profile (`ProviderProfileSchema`)
  - `403`: Provider not approved or suspended (`ErrorResponse`)

### `GET /providers/me/services`
- **Summary:** List authenticated provider's offered services
- **Tag:** Providers | **Operation ID:** `listMyProviderServices` | **Auth:** Required
- **Responses:**
  - `200`: Provider services list (`ProviderServiceListResponse`)

### `POST /providers/me/services`
- **Summary:** Add or update an offered service with indicative price range (paise)
- **Tag:** Providers | **Operation ID:** `addProviderService` | **Auth:** Required
- **Request Body:** `ProviderServiceRequest`
- **Responses:**
  - `201`: Provider service saved (`ProviderServiceSchema`)
  - `403`: Provider must be approved (`ErrorResponse`)

### `DELETE /providers/me/services/{service_id}`
- **Summary:** Soft-deactivate a provider service
- **Tag:** Providers | **Operation ID:** `deleteProviderService` | **Auth:** Required
- **Parameters:**
  - `service_id` (path, required=True)
- **Responses:**
  - `200`: Service deactivated (`MessageResponse`)
  - `404`: Service not found (`ErrorResponse`)

### `GET /providers/me/areas`
- **Summary:** List authenticated provider's PIN-code areas
- **Tag:** Providers | **Operation ID:** `listMyProviderAreas` | **Auth:** Required
- **Responses:**
  - `200`: Provider areas list (`ProviderAreaListResponse`)

### `POST /providers/me/areas`
- **Summary:** Add a PIN-code coverage area
- **Tag:** Providers | **Operation ID:** `addProviderArea` | **Auth:** Required
- **Request Body:** `ProviderAreaRequest`
- **Responses:**
  - `201`: Provider area saved (`ProviderAreaSchema`)

### `DELETE /providers/me/areas/{area_id}`
- **Summary:** Soft-deactivate a provider PIN-code area
- **Tag:** Providers | **Operation ID:** `deleteProviderArea` | **Auth:** Required
- **Parameters:**
  - `area_id` (path, required=True)
- **Responses:**
  - `200`: Area deactivated (`MessageResponse`)

### `GET /admin/providers/pending`
- **Summary:** List providers awaiting verification (paginated)
- **Tag:** Admin | **Operation ID:** `listPendingProviders` | **Auth:** Required
- **Parameters:**
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Pending providers (`ProviderListResponse`)
  - `403`: Requires ADMIN role (`ErrorResponse`)

### `POST /admin/providers/{provider_id}/decision`
- **Summary:** Approve, reject, or suspend a provider
- **Tag:** Admin | **Operation ID:** `decideProviderVerification` | **Auth:** Required
- **Parameters:**
  - `provider_id` (path, required=True)
- **Request Body:** `ProviderDecisionRequest`
- **Responses:**
  - `200`: Provider verification updated and audit logged (`ProviderProfileSchema`)

### `GET /admin/categories`
- **Summary:** List all service categories including inactive
- **Tag:** Admin | **Operation ID:** `adminListCategories` | **Auth:** Required
- **Responses:**
  - `200`: Categories list (`CategoryListResponse`)

### `POST /admin/categories`
- **Summary:** Create a service category
- **Tag:** Admin | **Operation ID:** `adminCreateCategory` | **Auth:** Required
- **Request Body:** `CategoryRequest`
- **Responses:**
  - `201`: Category created (`CategorySchema`)

### `PATCH /admin/categories/{category_id}`
- **Summary:** Update category requires_quotation or is_active flags
- **Tag:** Admin | **Operation ID:** `adminUpdateCategory` | **Auth:** Required
- **Parameters:**
  - `category_id` (path, required=True)
- **Request Body:** `CategoryUpdateRequest`
- **Responses:**
  - `200`: Category updated (`CategorySchema`)

### `GET /admin/audit`
- **Summary:** List audit log entries (paginated)
- **Tag:** Admin | **Operation ID:** `adminListAuditLogs` | **Auth:** Required
- **Parameters:**
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Audit log entries (`AuditLogListResponse`)

### `GET /me`
- **Summary:** Get customer profile details
- **Tag:** Customer | **Operation ID:** `getMyProfile` | **Auth:** Required
- **Responses:**
  - `200`: Profile details (`CustomerProfileResponse`)

### `PUT /me`
- **Summary:** Update permitted profile fields
- **Tag:** Customer | **Operation ID:** `updateMyProfile` | **Auth:** Required
- **Request Body:** `CustomerProfileUpdateRequest`
- **Responses:**
  - `200`: Updated profile (`CustomerProfileResponse`)

### `GET /vehicles`
- **Summary:** List signed-in customer's active vehicles (paginated)
- **Tag:** Vehicles | **Operation ID:** `listMyVehicles` | **Auth:** Required
- **Parameters:**
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Paginated vehicles (`VehicleListResponse`)

### `POST /vehicles`
- **Summary:** Add a two-wheeler or four-wheeler
- **Tag:** Vehicles | **Operation ID:** `createVehicle` | **Auth:** Required
- **Request Body:** `VehicleRequest`
- **Responses:**
  - `201`: Vehicle created (`VehicleSchema`)

### `GET /vehicles/{vehicle_id}`
- **Summary:** Get own vehicle by ID
- **Tag:** Vehicles | **Operation ID:** `getVehicle` | **Auth:** Required
- **Parameters:**
  - `vehicle_id` (path, required=True)
- **Responses:**
  - `200`: Vehicle details (`VehicleSchema`)
  - `404`: Vehicle not found (`ErrorResponse`)

### `PUT /vehicles/{vehicle_id}`
- **Summary:** Update own vehicle
- **Tag:** Vehicles | **Operation ID:** `updateVehicle` | **Auth:** Required
- **Parameters:**
  - `vehicle_id` (path, required=True)
- **Request Body:** `VehicleRequest`
- **Responses:**
  - `200`: Updated vehicle (`VehicleSchema`)

### `DELETE /vehicles/{vehicle_id}`
- **Summary:** Soft-deactivate own vehicle
- **Tag:** Vehicles | **Operation ID:** `deleteVehicle` | **Auth:** Required
- **Parameters:**
  - `vehicle_id` (path, required=True)
- **Responses:**
  - `200`: Vehicle deactivated (`MessageResponse`)

### `GET /requests`
- **Summary:** List signed-in customer's breakdown requests (paginated)
- **Tag:** Requests | **Operation ID:** `listMyRequests` | **Auth:** Required
- **Parameters:**
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Paginated requests (`BreakdownRequestListResponse`)

### `POST /requests`
- **Summary:** Create a breakdown request (supports Idempotency-Key and optional photo)
- **Tag:** Requests | **Operation ID:** `createBreakdownRequest` | **Auth:** Required
- **Parameters:**
  - `Idempotency-Key` (header, required=False)
- **Request Body:** `BreakdownRequestCreate`
- **Responses:**
  - `201`: Breakdown request created (`BreakdownRequestSchema`)
  - `409`: Idempotency key reused with a different payload (`ErrorResponse`)
  - `422`: Validation error (`ErrorResponse`)

### `GET /requests/{request_id}`
- **Summary:** Get breakdown request details (owner, assigned provider, or admin)
- **Tag:** Requests | **Operation ID:** `getBreakdownRequest` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Responses:**
  - `200`: Request details (`BreakdownRequestSchema`)
  - `404`: Request not found (`ErrorResponse`)

### `GET /requests/{request_id}/updates`
- **Summary:** Get request, provider-attempt and quotation state for client polling
- **Tag:** Requests | **Operation ID:** `getRequestUpdates` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Responses:**
  - `200`: Current request and live lifecycle state (`object`)

### `GET /requests/{request_id}/photo`
- **Summary:** Download breakdown photo (owner, assigned provider, or admin only)
- **Tag:** Requests | **Operation ID:** `getBreakdownRequestPhoto` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Responses:**
  - `200`: Image binary (`—`)
  - `404`: Request or photo not found (`ErrorResponse`)

### `GET /providers/match-preview`
- **Summary:** Preview eligible matching providers for a service category and 6-digit PIN code
- **Tag:** Matching | **Operation ID:** `previewMatchingProviders` | **Auth:** Required
- **Parameters:**
  - `category_id` (query, required=True)
  - `pin_code` (query, required=True)
  - `locality` (query, required=False)
  - `landmark` (query, required=False)
- **Responses:**
  - `200`: Matching verified and available providers with estimates (`MatchListResponse`)
  - `422`: Invalid category_id or pin_code (`ErrorResponse`)

### `GET /requests/{request_id}/matches`
- **Summary:** List eligible matching providers for a pending breakdown request
- **Tag:** Matching | **Operation ID:** `getMatchingProviders` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Responses:**
  - `200`: Matching providers with explainable reasons and estimates (`MatchListResponse`)
  - `404`: Request not found (`ErrorResponse`)

### `POST /requests/{request_id}/select-provider`
- **Summary:** Select an eligible provider for a pending request (supports Idempotency-Key)
- **Tag:** Requests | **Operation ID:** `selectProvider` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
  - `Idempotency-Key` (header, required=False)
- **Request Body:** `SelectProviderRequest`
- **Responses:**
  - `201`: Provider attempt offered (`ProviderAttemptSchema`)
  - `409`: Provider ineligible, already attempted, or offer already pending (`ErrorResponse`)

### `GET /provider/requests`
- **Summary:** List provider's offered and assigned requests (paginated)
- **Tag:** Provider Actions | **Operation ID:** `listProviderRequests` | **Auth:** Required
- **Parameters:**
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Provider requests with attempt status and time remaining (`ProviderRequestListResponse`)

### `POST /provider/requests/{request_id}/accept`
- **Summary:** Atomically accept a pending offered request
- **Tag:** Provider Actions | **Operation ID:** `acceptProviderRequest` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Responses:**
  - `200`: Request accepted (`BreakdownRequestSchema`)
  - `409`: Already handled, expired, or provider at capacity (`ErrorResponse`)

### `POST /provider/requests/{request_id}/reject`
- **Summary:** Reject an offered request with a reason (request stays PENDING)
- **Tag:** Provider Actions | **Operation ID:** `rejectProviderRequest` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Request Body:** `RejectRequestBody`
- **Responses:**
  - `200`: Attempt marked REJECTED; request remains PENDING (`ProviderAttemptSchema`)

### `POST /provider/requests/{request_id}/quotation`
- **Summary:** Submit or revise a quotation (creates a new versioned row)
- **Tag:** Quotations | **Operation ID:** `submitQuotation` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
  - `Idempotency-Key` (header, required=False)
- **Request Body:** `QuotationCreateRequest`
- **Responses:**
  - `201`: Quotation proposed (`QuotationSchema`)

### `GET /requests/{request_id}/quotations`
- **Summary:** List quotation history for a request
- **Tag:** Quotations | **Operation ID:** `listQuotations` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Responses:**
  - `200`: Quotations list (`QuotationListResponse`)

### `POST /requests/{request_id}/quotation/decision`
- **Summary:** Customer accepts or declines the latest proposed quotation
- **Tag:** Quotations | **Operation ID:** `decideQuotation` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
  - `Idempotency-Key` (header, required=False)
- **Request Body:** `QuotationDecisionRequest`
- **Responses:**
  - `200`: Quotation decision recorded (`QuotationSchema`)

### `POST /provider/requests/{request_id}/status`
- **Summary:** Transition request status via central StatusMachine
- **Tag:** Requests | **Operation ID:** `updateRequestStatus` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
  - `Idempotency-Key` (header, required=False)
- **Request Body:** `StatusUpdateRequest`
- **Responses:**
  - `200`: Status updated (`BreakdownRequestSchema`)
  - `409`: Illegal status transition or missing required quotation (`ErrorResponse`)

### `POST /requests/{request_id}/cancel`
- **Summary:** Cancel a breakdown request according to policy
- **Tag:** Requests | **Operation ID:** `cancelRequest` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
  - `Idempotency-Key` (header, required=False)
- **Request Body:** `CancelRequest`
- **Responses:**
  - `200`: Request cancelled (`BreakdownRequestSchema`)
  - `409`: Cancellation blocked in current state (`ErrorResponse`)

### `POST /requests/{request_id}/switch-provider`
- **Summary:** Release an accepted or on-the-way provider and reopen matching
- **Tag:** Requests | **Operation ID:** `switchRequestProvider` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Request Body:** `object`
- **Responses:**
  - `200`: Request reopened and previous assignment released (`BreakdownRequestSchema`)
  - `409`: Request cannot be switched in its current state (`ErrorResponse`)

### `GET /requests/{request_id}/history`
- **Summary:** Get timestamped status history for a request
- **Tag:** Requests | **Operation ID:** `getRequestHistory` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Responses:**
  - `200`: Status history rows (`StatusHistoryListResponse`)

### `GET /requests/{request_id}/summary`
- **Summary:** Get completed-service summary
- **Tag:** Requests | **Operation ID:** `getServiceSummary` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Responses:**
  - `200`: Completed service summary (`ServiceSummaryResponse`)

### `POST /requests/{request_id}/review`
- **Summary:** Submit one customer review after request is COMPLETED
- **Tag:** Reviews | **Operation ID:** `submitReview` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
  - `Idempotency-Key` (header, required=False)
- **Request Body:** `ReviewCreateRequest`
- **Responses:**
  - `201`: Review submitted (`ReviewSchema`)

### `GET /admin/dashboard`
- **Summary:** Get admin dashboard statistics derived from stored records
- **Tag:** Admin | **Operation ID:** `getAdminDashboard` | **Auth:** Required
- **Responses:**
  - `200`: Admin dashboard counts (`AdminDashboardResponse`)

### `GET /admin/requests`
- **Summary:** List all breakdown requests for admin monitoring (paginated)
- **Tag:** Admin | **Operation ID:** `adminListRequests` | **Auth:** Required
- **Parameters:**
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Paginated requests (`BreakdownRequestListResponse`)

### `GET /admin/users`
- **Summary:** List users with optional search and role filter (paginated)
- **Tag:** Admin | **Operation ID:** `adminListUsers` | **Auth:** Required
- **Parameters:**
  - `q` (query, required=False)
  - `role` (query, required=False)
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Paginated users (`UserListResponse`)

### `GET /admin/providers`
- **Summary:** List all providers with optional search and status filter (paginated)
- **Tag:** Admin | **Operation ID:** `adminListProviders` | **Auth:** Required
- **Parameters:**
  - `q` (query, required=False)
  - `status` (query, required=False)
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Paginated providers (`ProviderListResponse`)

### `GET /providers/me/documents`
- **Summary:** List verification documents uploaded by the current provider
- **Tag:** Providers | **Operation ID:** `listMyProviderDocuments` | **Auth:** Required
- **Responses:**
  - `200`: Provider verification documents (`object`)

### `POST /providers/me/documents`
- **Summary:** Upload a private provider verification document
- **Tag:** Providers | **Operation ID:** `uploadProviderDocument` | **Auth:** Required
- **Request Body:** `—`
- **Responses:**
  - `201`: Document uploaded for review (`ProviderDocument`)
  - `422`: Missing or invalid document (`ErrorResponse`)

### `POST /admin/provider-documents/{document_id}/decision`
- **Summary:** Approve or reject a provider verification document
- **Tag:** Admin | **Operation ID:** `decideProviderDocument` | **Auth:** Required
- **Parameters:**
  - `document_id` (path, required=True)
- **Request Body:** `object`
- **Responses:**
  - `200`: Document review recorded (`ProviderDocument`)
  - `404`: Document not found (`—`)

### `GET /admin/provider-documents/{document_id}/file`
- **Summary:** Download a private provider document for review
- **Tag:** Admin | **Operation ID:** `downloadProviderDocument` | **Auth:** Required
- **Parameters:**
  - `document_id` (path, required=True)
- **Responses:**
  - `200`: Original verification file (`—`)
  - `404`: Document not found (`—`)

### `GET /admin/analytics`
- **Summary:** Get request counts and response-time analytics
- **Tag:** Admin | **Operation ID:** `getAdminRequestAnalytics` | **Auth:** Required
- **Responses:**
  - `200`: Aggregate request analytics (`object`)

### `POST /admin/requests/{request_id}/reassign`
- **Summary:** Reassign an eligible request to another provider
- **Tag:** Admin | **Operation ID:** `reassignAdminRequest` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Request Body:** `object`
- **Responses:**
  - `200`: Request reassigned (`BreakdownRequestSchema`)
  - `409`: Request cannot be reassigned in its current state (`—`)

### `POST /requests/{request_id}/complaints`
- **Summary:** Submit a complaint for an authorized request
- **Tag:** Complaints | **Operation ID:** `createRequestComplaint` | **Auth:** Required
- **Parameters:**
  - `request_id` (path, required=True)
- **Request Body:** `object`
- **Responses:**
  - `201`: Complaint created (`Complaint`)
  - `422`: Invalid complaint details (`—`)

### `GET /admin/complaints`
- **Summary:** List complaints for administrative review
- **Tag:** Complaints | **Operation ID:** `listAdminComplaints` | **Auth:** Required
- **Parameters:**
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Paginated complaints (`object`)

### `PATCH /admin/complaints/{complaint_id}`
- **Summary:** Update complaint status and administrative note
- **Tag:** Complaints | **Operation ID:** `updateAdminComplaint` | **Auth:** Required
- **Parameters:**
  - `complaint_id` (path, required=True)
- **Request Body:** `object`
- **Responses:**
  - `200`: Complaint updated (`Complaint`)
  - `404`: Complaint not found (`—`)

### `GET /notifications`
- **Summary:** List authenticated user's in-app notifications (paginated)
- **Tag:** Notifications | **Operation ID:** `listNotifications` | **Auth:** Required
- **Parameters:**
  - `page` (query, required=False)
  - `per_page` (query, required=False)
- **Responses:**
  - `200`: Paginated notifications (`NotificationListResponse`)

### `GET /notifications/unread-count`
- **Summary:** Get unread notification count for authenticated user
- **Tag:** Notifications | **Operation ID:** `getUnreadNotificationCount` | **Auth:** Required
- **Responses:**
  - `200`: Unread count (`UnreadCountResponse`)

### `POST /notifications/{notification_id}/read`
- **Summary:** Mark a single owned notification as read
- **Tag:** Notifications | **Operation ID:** `markNotificationRead` | **Auth:** Required
- **Parameters:**
  - `notification_id` (path, required=True)
- **Responses:**
  - `200`: Marked as read (`NotificationSchema`)
  - `404`: Notification not found (`ErrorResponse`)

### `POST /notifications/read-all`
- **Summary:** Mark all notifications as read for authenticated user
- **Tag:** Notifications | **Operation ID:** `markAllNotificationsRead` | **Auth:** Required
- **Responses:**
  - `200`: All marked as read (`MessageResponse`)

## Schemas

### `HealthResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `status` | `string` | Yes | e.g. `ok` |
| `service` | `string` | Yes | e.g. `roadresq-api` |
| `version` | `string` | Yes | e.g. `v1` |

### `MessageResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `message` | `string` | Yes |  |

### `ProviderDocument`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `provider_id` | `integer` | Yes |  |
| `document_type` | `string` | Yes |  |
| `original_filename` | `string` | Yes |  |
| `status` | `string` | Yes |  |
| `review_note` | `string (nullable)` | No |  |

### `Complaint`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `request_id` | `integer` | Yes |  |
| `reporter_user_id` | `integer` | Yes |  |
| `subject` | `string` | Yes |  |
| `description` | `string` | Yes |  |
| `status` | `string` | Yes |  |
| `admin_note` | `string (nullable)` | No |  |
| `resolved_by_user_id` | `integer (nullable)` | No |  |

### `PaginationMeta`
| Field | Type | Required | Notes |
|---|---|---|---|
| `page` | `integer` | Yes | e.g. `1` |
| `per_page` | `integer` | Yes | e.g. `20` |
| `total` | `integer` | Yes | e.g. `5` |
| `pages` | `integer` | Yes | e.g. `1` |

### `RegisterRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | `string` | Yes | e.g. `Asha Rao` |
| `email` | `string` | Yes | e.g. `asha@example.com` |
| `phone` | `string` | Yes | e.g. `9876543210` |
| `password` | `string` | Yes |  |
| `role` | `string` | No |  |

### `LoginRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `email` | `string` | Yes |  |
| `password` | `string` | Yes |  |

### `RefreshRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `refresh_token` | `string` | Yes |  |

### `UserSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `name` | `string` | Yes |  |
| `email` | `string` | Yes |  |
| `phone` | `string` | Yes |  |
| `role` | `string` | Yes |  |
| `account_status` | `string` | Yes |  |
| `created_at` | `string` | Yes |  |

### `AuthResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `access_token` | `string` | Yes |  |
| `refresh_token` | `string` | Yes |  |
| `token_type` | `string` | Yes | e.g. `Bearer` |
| `expires_in` | `integer` | Yes | e.g. `900` |
| `user` | `UserSchema` | Yes |  |

### `CategorySchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `name` | `string` | Yes | e.g. `Towing` |
| `description` | `string` | Yes |  |
| `requires_quotation` | `boolean` | Yes | e.g. `True` |
| `is_active` | `boolean` | Yes | e.g. `True` |

### `CategoryRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | `string` | Yes |  |
| `description` | `string` | No |  |
| `requires_quotation` | `boolean` | No |  |

### `CategoryUpdateRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `description` | `string` | No |  |
| `requires_quotation` | `boolean` | No |  |
| `is_active` | `boolean` | No |  |

### `CategoryListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |
| `pagination` | `PaginationMeta` | Yes |  |

### `ProviderProfileRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `business_name` | `string` | Yes | e.g. `Indiranagar Auto Aid` |
| `address` | `string` | Yes | e.g. `100 Feet Road, Indiranagar, Bengaluru` |

### `ProviderProfileSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `user_id` | `integer` | Yes |  |
| `business_name` | `string` | Yes |  |
| `address` | `string` | Yes |  |
| `verification_status` | `string` | Yes |  |
| `availability_status` | `string` | Yes |  |
| `active_job_count` | `integer` | Yes |  |
| `max_active_jobs` | `integer` | Yes |  |
| `rating_avg` | `number (nullable)` | No |  |
| `rating_count` | `integer` | No |  |

### `ProviderListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |
| `pagination` | `PaginationMeta` | Yes |  |

### `AvailabilityRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `availability_status` | `string` | Yes |  |

### `ProviderServiceRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `category_id` | `integer` | Yes |  |
| `indicative_min_price` | `integer` | Yes |  |
| `indicative_max_price` | `integer` | Yes |  |

### `ProviderServiceSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `provider_id` | `integer` | Yes |  |
| `category_id` | `integer` | Yes |  |
| `category_name` | `string` | No |  |
| `indicative_min_price` | `integer` | Yes |  |
| `indicative_max_price` | `integer` | Yes |  |
| `is_active` | `boolean` | Yes |  |

### `ProviderServiceListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |

### `ProviderAreaRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `pin_code` | `string` | Yes | e.g. `560038` |
| `locality` | `string` | Yes | e.g. `Indiranagar` |

### `ProviderAreaSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `provider_id` | `integer` | Yes |  |
| `pin_code` | `string` | Yes |  |
| `locality` | `string` | Yes |  |
| `is_active` | `boolean` | Yes |  |

### `ProviderAreaListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |

### `ProviderDecisionRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `decision` | `string` | Yes |  |
| `note` | `string` | No |  |

### `AuditLogSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `actor_user_id` | `integer` | Yes |  |
| `action` | `string` | Yes |  |
| `entity_type` | `string` | Yes |  |
| `entity_id` | `integer (nullable)` | No |  |
| `metadata` | `object` | No |  |
| `created_at` | `string` | Yes |  |

### `AuditLogListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |
| `pagination` | `PaginationMeta` | Yes |  |

### `CustomerProfileResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `user` | `UserSchema` | Yes |  |
| `preferred_area` | `string (nullable)` | No |  |
| `emergency_contact` | `string (nullable)` | No |  |

### `CustomerProfileUpdateRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | `string` | No |  |
| `phone` | `string` | No |  |
| `preferred_area` | `string` | No |  |
| `emergency_contact` | `string` | No |  |

### `UserListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |
| `pagination` | `PaginationMeta` | Yes |  |

### `VehicleRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `vehicle_type` | `string` | Yes |  |
| `make` | `string` | Yes | e.g. `Honda` |
| `model` | `string` | Yes | e.g. `Activa 6G` |
| `registration_number` | `string` | Yes | e.g. `KA01AB1234` |

### `VehicleSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `customer_id` | `integer` | Yes |  |
| `vehicle_type` | `string` | Yes |  |
| `make` | `string` | Yes |  |
| `model` | `string` | Yes |  |
| `registration_number` | `string` | Yes |  |
| `is_active` | `boolean` | Yes |  |

### `VehicleListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |
| `pagination` | `PaginationMeta` | Yes |  |

### `BreakdownRequestCreate`
| Field | Type | Required | Notes |
|---|---|---|---|
| `vehicle_id` | `integer` | Yes |  |
| `category_id` | `integer` | Yes |  |
| `pin_code` | `string` | Yes | e.g. `560038` |
| `locality` | `string` | Yes | e.g. `Indiranagar` |
| `landmark` | `string` | Yes | e.g. `Near Metro Station` |
| `description` | `string` | Yes | e.g. `Rear tyre puncture` |

### `BreakdownRequestSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `reference_number` | `string` | Yes | e.g. `RRQ-20261205-A1B2C3` |
| `customer_id` | `integer` | Yes |  |
| `vehicle_id` | `integer` | Yes |  |
| `category_id` | `integer` | Yes |  |
| `pin_code` | `string` | Yes |  |
| `locality` | `string` | Yes |  |
| `landmark` | `string` | Yes |  |
| `description` | `string` | Yes |  |
| `has_photo` | `boolean` | No |  |
| `assigned_provider_id` | `integer (nullable)` | No |  |
| `status` | `string` | Yes |  |
| `created_at` | `string` | Yes |  |
| `updated_at` | `string` | No |  |

### `BreakdownRequestListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |
| `pagination` | `PaginationMeta` | Yes |  |

### `MatchedProviderSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `provider_id` | `integer` | Yes |  |
| `business_name` | `string` | Yes |  |
| `address` | `string` | No |  |
| `locality` | `string` | No |  |
| `pin_code` | `string` | No |  |
| `category_name` | `string` | No |  |
| `indicative_min_price` | `integer` | Yes |  |
| `indicative_max_price` | `integer` | Yes |  |
| `is_estimate` | `boolean` | Yes | e.g. `True` |
| `is_demo` | `boolean` | No | e.g. `False` |
| `rating_avg` | `number (nullable)` | No |  |
| `rating_count` | `integer` | No |  |
| `description` | `string` | No |  |
| `experience_label` | `string` | No |  |
| `availability_label` | `string` | No |  |
| `sample_reviews` | `array` | No |  |
| `why_matches` | `string` | Yes |  |

### `MatchListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |
| `is_demo_mode` | `boolean` | No | e.g. `False` |
| `disclaimer` | `string (nullable)` | No |  |
| `message` | `string` | Yes |  |

### `SelectProviderRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `provider_id` | `integer` | Yes |  |

### `RejectRequestBody`
| Field | Type | Required | Notes |
|---|---|---|---|
| `reason` | `string` | Yes | e.g. `Currently occupied with another breakdown` |

### `ProviderAttemptSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `request_id` | `integer` | Yes |  |
| `provider_id` | `integer` | Yes |  |
| `outcome` | `string` | Yes |  |
| `offered_at` | `string` | Yes |  |
| `expires_at` | `string` | Yes |  |
| `responded_at` | `string (nullable)` | No |  |
| `rejection_reason` | `string (nullable)` | No |  |
| `seconds_remaining` | `integer` | No |  |

### `ProviderRequestItemSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `request` | `BreakdownRequestSchema` | Yes |  |
| `attempt` | `ProviderAttemptSchema` | Yes |  |

### `ProviderRequestListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |
| `pagination` | `PaginationMeta` | Yes |  |

### `QuotationCreateRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `amount` | `integer` | Yes | e.g. `85000` |
| `notes` | `string` | No | e.g. `Includes tow truck base charge` |

### `QuotationDecisionRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `decision` | `string` | Yes |  |

### `QuotationSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `request_id` | `integer` | Yes |  |
| `provider_id` | `integer` | Yes |  |
| `version` | `integer` | Yes |  |
| `amount` | `integer` | Yes |  |
| `currency` | `string` | Yes | e.g. `INR` |
| `notes` | `string (nullable)` | No |  |
| `status` | `string` | Yes |  |
| `created_at` | `string` | Yes |  |
| `decided_at` | `string (nullable)` | No |  |

### `QuotationListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |

### `StatusUpdateRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `status` | `string` | Yes |  |
| `note` | `string` | No |  |

### `CancelRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `note` | `string` | No |  |

### `StatusHistorySchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `request_id` | `integer` | Yes |  |
| `old_status` | `string (nullable)` | No |  |
| `new_status` | `string` | Yes |  |
| `actor_user_id` | `integer` | Yes |  |
| `note` | `string (nullable)` | No |  |
| `created_at` | `string` | Yes |  |

### `StatusHistoryListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |

### `ReviewCreateRequest`
| Field | Type | Required | Notes |
|---|---|---|---|
| `rating` | `integer` | Yes |  |
| `comment` | `string` | No |  |

### `ReviewSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `request_id` | `integer` | Yes |  |
| `customer_id` | `integer` | Yes |  |
| `provider_id` | `integer` | Yes |  |
| `rating` | `integer` | Yes |  |
| `comment` | `string (nullable)` | No |  |
| `created_at` | `string` | Yes |  |

### `ServiceSummaryResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `request` | `BreakdownRequestSchema` | Yes |  |
| `accepted_quotation` | `QuotationSchema (nullable)` | No |  |
| `review` | `ReviewSchema (nullable)` | No |  |
| `history` | `array` | Yes |  |

### `AdminDashboardResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `total_users` | `integer` | Yes |  |
| `pending_providers` | `integer` | Yes |  |
| `approved_providers` | `integer` | Yes |  |
| `total_requests` | `integer` | Yes |  |
| `active_requests` | `integer` | Yes |  |
| `completed_requests` | `integer` | Yes |  |

### `NotificationSchema`
| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `integer` | Yes |  |
| `user_id` | `integer` | Yes |  |
| `event_type` | `string` | Yes |  |
| `title` | `string` | Yes |  |
| `message` | `string` | Yes |  |
| `entity_type` | `string (nullable)` | No |  |
| `entity_id` | `integer (nullable)` | No |  |
| `is_read` | `boolean` | Yes |  |
| `created_at` | `string` | Yes |  |

### `NotificationListResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `items` | `array` | Yes |  |
| `pagination` | `PaginationMeta` | Yes |  |

### `UnreadCountResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `unread_count` | `integer` | Yes |  |

### `ErrorDetail`
| Field | Type | Required | Notes |
|---|---|---|---|
| `code` | `string` | Yes | e.g. `VALIDATION_ERROR` |
| `message` | `string` | Yes | e.g. `Human-readable explanation` |
| `fields` | `object (nullable)` | Yes |  |

### `ErrorResponse`
| Field | Type | Required | Notes |
|---|---|---|---|
| `error` | `ErrorDetail` | Yes |  |
