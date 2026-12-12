# API Reference — TrafficVision AI

**Base URL:** `http://localhost:8000`
**API Version Prefix:** `/api/v1`
**Authentication:** Bearer JWT token in `Authorization` header

---


> The complete, always-current list of endpoints, access rules, parameters and schemas is generated from the code in [`API_ENDPOINTS.md`](API_ENDPOINTS.md). This document explains behaviour and gives examples.

## Health & Readiness Probes

All three are public (no token).

### `GET /api/v1/health`
Service metadata: `{"status": "healthy", "service": "...", "version": "...", "environment": "...", "timestamp": "..."}`.

### `GET /api/v1/health/live`
Process liveness. Always `200 {"status": "alive", "timestamp": "..."}` while the process runs.

### `GET /api/v1/health/ready`
Readiness: database connectivity plus ML model status.

**200**
```json
{
  "status": "ready",
  "database": "connected",
  "models": {"loaded": true, "horizons": [15, 30, 60], "artifacts": ["speed_model_h15_v1", "..."],
             "training_datasets": ["pems08_canonical"], "congestion_source": "speed/limit ratio (AUDIT-007)"},
  "ingestion": {"enabled": true, "owner_active": true},
  "service": "TrafficVision AI",
  "timestamp": "2026-11-30T10:00:00+00:00"
}
```
**503** `{"status": "unready", "database": "disconnected" | "connected", ...}` when the database is unreachable, or when models are required (`ML_MODELS_REQUIRED`, default true in production) but not loaded.

`ingestion` is informational and never affects readiness: `{"enabled": false}` when this deployment has ingestion off; otherwise `owner_active` says whether some process (this instance, another one or the dedicated worker) holds an unexpired ingestion lease — `null` if that could not be determined. Owner identities are not exposed.

---

## Authentication

### `POST /api/v1/auth/register`

Register a new user account.

**Request Body**
```json
{
  "full_name": "Jane Doe",
  "email": "jane.doe@example.com",
  "password": "Str0ng1Pass"
}
```

| Field | Type | Rules |
|-------|------|-------|
| `full_name` | string | 2–255 characters, required |
| `email` | string | Valid email format, unique, required |
| `password` | string | 8–128 chars, letter + digit, at most 72 bytes UTF-8 (bcrypt limit; longer passwords are rejected, never truncated) |

**Response 201 — Created**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "full_name": "Jane Doe",
  "email": "jane.doe@example.com",
  "role": "PUBLIC_USER",
  "is_active": true,
  "is_verified": false,
  "created_at": "2025-01-15T10:30:00+00:00",
  "updated_at": "2025-01-15T10:30:00+00:00"
}
```

**Error Responses**

| Status | error_code | Cause |
|--------|-----------|-------|
| 409 | `CONFLICT` | Email already registered |
| 422 | `VALIDATION_ERROR` | Invalid/missing fields |
| 429 | `RATE_LIMITED` | Too many registrations from this client IP; see `Retry-After` |

---

### `POST /api/v1/auth/login`

Authenticate and receive a JWT access token.

**Request Body**
```json
{
  "email": "jane.doe@example.com",
  "password": "Str0ng1Pass"
}
```

**Response 200 — OK**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

| Field | Description |
|-------|-------------|
| `access_token` | Signed JWT string |
| `token_type` | Always `"bearer"` |
| `expires_in` | Seconds until expiry (default: 1800) |

**Using the token in subsequent requests:**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**Error Responses**

| Status | error_code | Cause |
|--------|-----------|-------|
| 401 | `UNAUTHORIZED` | Wrong email or password (same message for unknown emails) |
| 403 | `ACCOUNT_INACTIVE` | Account has been deactivated |
| 422 | `VALIDATION_ERROR` | Invalid request format |
| 429 | `RATE_LIMITED` | Too many attempts from this client IP, or too many failed logins for this email (from this IP, or in total). Honour `Retry-After` (seconds; readable cross-origin). |

---

### `POST /api/v1/auth/logout`

Acknowledge a logout request. The client must discard the token.

> JWTs are stateless — the server cannot invalidate a token without a blacklist (Redis). The client is responsible for deleting the stored token.

**No request body required.**

**Response 200 — OK**
```json
{
  "message": "Successfully logged out."
}
```

---

## User Management

> All endpoints in this section require a valid Bearer JWT.

### `GET /api/v1/users/me`

Return the authenticated user's profile.

**Headers**
```
Authorization: Bearer <access_token>
```

**Response 200 — OK**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "full_name": "Jane Doe",
  "email": "jane.doe@example.com",
  "role": "PUBLIC_USER",
  "is_active": true,
  "is_verified": false,
  "created_at": "2025-01-15T10:30:00+00:00",
  "updated_at": "2025-01-15T10:30:00+00:00"
}
```

**Error Responses**

| Status | error_code | Cause |
|--------|-----------|-------|
| 403 | `HTTP_ERROR` | Missing Authorization header |
| 401 | `UNAUTHORIZED` | Invalid or expired token |

---

### `PUT /api/v1/users/me`

Update the authenticated user's mutable profile fields.

All fields are optional. Only provided fields are updated.

**Headers**
```
Authorization: Bearer <access_token>
Content-Type: application/json
```

**Request Body (all fields optional)**
```json
{
  "full_name": "Jane Smith",
  "password": "NewStr0ng1Pass",
  "current_password": "OldStr0ng1Pass"
}
```

| Field | Type | Rules |
|-------|------|-------|
| `full_name` | string \| null | 2–255 characters |
| `password` | string \| null | 8–128 chars, letter + digit, **at most 72 bytes UTF-8** |
| `current_password` | string \| null | **Required when `password` is set** |

**Response 200 — OK** — Returns the updated profile (same shape as `GET /users/me`). After a password change **every existing token is revoked, including the one used for this request**: the client must sign in again.

**Error Responses**

| Status | error_code | Cause |
|--------|-----------|-------|
| 400 | `INVALID_CURRENT_PASSWORD` | `current_password` is wrong (session stays valid) |
| 401 | `UNAUTHORIZED` | Invalid/expired/revoked token |
| 422 | `VALIDATION_ERROR` | Field validation failure (incl. missing `current_password`) |
| 429 | `RATE_LIMITED` | Too many wrong current-password attempts; see `Retry-After` |

---

### ADMIN user management

All endpoints below require the `ADMIN` role (`403 FORBIDDEN` for `TRAFFIC_CONTROLLER` and `PUBLIC_USER`). Responses use the `UserRead` shape from `/users/me`; password hashes are never returned. The first ADMIN is created with `backend/scripts/create_admin.py` (see `docs/deployment.md`).

#### `GET /api/v1/users`
List users ordered by creation time.

| Query | Type | Default | Notes |
|---|---|---|---|
| `skip` | int ≥ 0 | 0 | Offset |
| `limit` | int 1–200 | 50 | Page size |
| `role` | `ADMIN` \| `TRAFFIC_CONTROLLER` \| `PUBLIC_USER` | — | Optional filter |
| `is_active` | bool | — | Optional filter |

#### `GET /api/v1/users/{user_id}`
Return one user. `404 NOT_FOUND` if it does not exist; `422` for a malformed UUID.

#### `PATCH /api/v1/users/{user_id}/role`
```json
{ "role": "TRAFFIC_CONTROLLER" }
```
Changes the user's role. Unknown roles or extra fields → `422`. Demoting the **last active ADMIN** → `409 LAST_ACTIVE_ADMIN`.

#### `PATCH /api/v1/users/{user_id}/status`
```json
{ "is_active": false }
```
Deactivates (or reactivates) an account. Deactivated users are rejected on their next request (`403 ACCOUNT_INACTIVE`), including with previously issued tokens. Deactivating the **last active ADMIN** → `409 LAST_ACTIVE_ADMIN`.

Public registration (`POST /auth/register`) always creates `PUBLIC_USER`; any `role` field in the body is ignored.

---

## Traffic Cameras

Field-level schemas: see `API_ENDPOINTS.md` (generated).

### `GET /api/v1/cameras`
Any signed-in user. Query: `status`, `skip`, `limit`.

### `POST /api/v1/cameras` (ADMIN)
```json
{
  "name": "Baner Junction Cam 1",
  "location_name": "Baner Road / Pashan Link",
  "latitude": 18.559,
  "longitude": 73.789,
  "status": "ACTIVE",
  "description": "optional",
  "installed_at": "2026-01-10T00:00:00Z"
}
```
`name`, `location_name`, `latitude`, `longitude` are required. `status` is one of `ACTIVE`, `INACTIVE`, `MAINTENANCE`, `OFFLINE`.

### `GET /api/v1/cameras/{camera_id}`, `PUT /api/v1/cameras/{camera_id}` (ADMIN)
`PUT` accepts any subset of the create fields.

### `DELETE /api/v1/cameras/{camera_id}` (ADMIN)
`204`. **409 `CAMERA_IN_USE`** while any non-deleted segment references the camera. `404 CAMERA_NOT_FOUND`.

---

## Traffic Segments

### `GET /api/v1/segments`
Any signed-in user. Query: `status`, `skip`, `limit` (max 500).

### `POST /api/v1/segments` (ADMIN)
```json
{
  "name": "Hinjewadi Ph3 to Megapolis",
  "start_point": "Hinjewadi Phase 3",
  "end_point": "Megapolis Circle",
  "start_latitude": 18.588, "start_longitude": 73.689,
  "end_latitude": 18.592, "end_longitude": 73.707,
  "length_km": 2.4,
  "speed_limit_kmh": 60,
  "camera_id": null,
  "status": "ACTIVE"
}
```
All fields except `camera_id` and `status` are required. `status`: `ACTIVE`, `INACTIVE`, `UNDER_MAINTENANCE`, `CLOSED`.

### `GET /api/v1/segments/{segment_id}`, `PUT /api/v1/segments/{segment_id}` (ADMIN)
`PUT` accepts any subset of the create fields.

### `DELETE /api/v1/segments/{segment_id}` (ADMIN)
Soft delete. **400 `SEGMENT_HAS_ACTIVE_ALERTS`** while the segment has active alerts.

### `GET /api/v1/segments/{segment_id}/latest-reading`
Most recent reading of the segment (same shape as a reading below); `404` if none.

---

## Traffic Readings

### `GET /api/v1/readings`
Any signed-in user. Query: `segment_id`, `from_dt`, `to_dt`, `skip`, `limit` (max 1000). `from_dt >= to_dt` → **422 `INVALID_DATE_RANGE`**.

### `POST /api/v1/readings` (ADMIN, TRAFFIC_CONTROLLER)
```json
{
  "segment_id": "660e8400-e29b-41d4-a716-446655440001",
  "vehicle_count": 180,
  "average_speed_kmh": 22.5,
  "congestion_level": "HEAVY",
  "occupancy_percent": 41.0,
  "recorded_at": "2026-11-30T10:15:00Z"
}
```
`occupancy_percent` is optional. A `recorded_at` in the future → **422 `INVALID_READING_TIME`**. A reading for the same segment at exactly the same instant (any UTC offset; e.g. a client retry) → **409 `DUPLICATE_READING`**. `recorded_at` is stored and returned in UTC.

Manually submitted readings keep the `congestion_level` the client sends (an operator observation). Simulated readings, the demo seed and forecasts derive the level from speed / speed limit (`FREE_FLOW` > 80 %, `LIGHT` > 60 %, `MODERATE` > 40 %, `HEAVY` > 20 %, else `STANDSTILL`).

A reading drives live alerts through the same rules as simulated ingestion (HEAVY → HIGH, STANDSTILL → CRITICAL, recovery auto-resolves system alerts), but only if it is the newest reading for its segment and no older than `ALERT_EVALUATION_MAX_READING_AGE_MINUTES` (default 60). Older back-filled readings are stored without changing live alerts.

**201** returns the stored reading: the fields above plus `id` and `created_at`.

### `GET /api/v1/readings/{reading_id}`
`404 READING_NOT_FOUND` if absent.

---

## Traffic Alerts

> API endpoints for managing traffic alerts and incidents on segments.

### `GET /api/v1/alerts`

List traffic alerts. Accessible by any authenticated user.

**Query Parameters**
| Parameter | Type | Description |
|-----------|------|-------------|
| `segment_id` | UUID | Filter alerts for a specific segment |
| `status` | string | Filter by `ACTIVE`, `RESOLVED`, or `DISMISSED` |
| `severity` | string | Filter by `LOW`, `MEDIUM`, `HIGH`, or `CRITICAL` |
| `alert_type` | string | Filter by alert category (`CONGESTION`, `ACCIDENT`, etc) |
| `skip` | int | Pagination offset (default: 0) |
| `limit` | int | Pagination limit (default: 100, max 500) |

Results are ordered newest first (`created_at`, then `id`, so pages are stable). Filtering happens on the server; clients should request `status=ACTIVE` rather than filtering a page locally.

**Response headers**
| Header | Description |
|--------|-------------|
| `X-Total-Count` | Number of alerts matching the filters, ignoring `skip`/`limit` (exposed to browsers via CORS) |

**Response 200 — OK**
```json
[
  {
    "id": "770e8400-e29b-41d4-a716-446655440002",
    "segment_id": "660e8400-e29b-41d4-a716-446655440001",
    "title": "Severe Congestion",
    "description": "Traffic is completely stopped.",
    "alert_type": "CONGESTION",
    "severity": "CRITICAL",
    "status": "ACTIVE",
    "resolved_at": null,
    "created_at": "2025-01-15T10:30:00+00:00",
    "updated_at": "2025-01-15T10:30:00+00:00"
  }
]
```

---

### `POST /api/v1/alerts`

Create a new traffic alert. Requires `ADMIN` or `TRAFFIC_CONTROLLER` role.

**Request Body**
```json
{
  "segment_id": "660e8400-e29b-41d4-a716-446655440001",
  "title": "Severe Congestion",
  "description": "Traffic is completely stopped.",
  "alert_type": "CONGESTION",
  "severity": "CRITICAL"
}
```

**Response 201 — Created**
Returns the created alert object.

---

### `GET /api/v1/alerts/{alert_id}`

Get a specific traffic alert. Accessible by any authenticated user.

**Response 200 — OK**
```json
{
  "id": "770e8400-e29b-41d4-a716-446655440002",
  "segment_id": "660e8400-e29b-41d4-a716-446655440001",
  "title": "Severe Congestion",
  "description": "Traffic is completely stopped.",
  "alert_type": "CONGESTION",
  "severity": "CRITICAL",
  "status": "ACTIVE",
  "resolved_at": null,
  "created_at": "2025-01-15T10:30:00+00:00",
  "updated_at": "2025-01-15T10:30:00+00:00"
}
```

**Error Responses**
- `404 Not Found`: Alert does not exist or was soft-deleted.

---

### `PUT /api/v1/alerts/{alert_id}`

Update a traffic alert. Requires `ADMIN` or `TRAFFIC_CONTROLLER` role. 
Only fields like `title`, `description`, and `severity` can be updated.

**Response 200 — OK**
Returns the updated alert.
**Error Responses**
- `409 Conflict`: Raised if the alert is not in `ACTIVE` state.

---

### `PATCH /api/v1/alerts/{alert_id}/resolve`

Resolve a traffic alert. Requires `ADMIN` or `TRAFFIC_CONTROLLER` role.
Transitions status to `RESOLVED` and sets `resolved_at`.

**Response 200 — OK**
Returns the updated alert.

---

### `PATCH /api/v1/alerts/{alert_id}/dismiss`

Dismiss a traffic alert. Requires `ADMIN` or `TRAFFIC_CONTROLLER` role.
Transitions status to `DISMISSED` and sets `resolved_at`.

**Response 200 — OK**
Returns the updated alert.

---

### `DELETE /api/v1/alerts/{alert_id}`

Soft-delete an alert. Requires `ADMIN` role.

**Response 204 — No Content**
Successfully deleted.

---

## Traffic Predictions

> API endpoints for managing AI-driven traffic predictions.

### `POST /api/v1/predictions/segment/{segment_id}/forecast`

ADMIN, TRAFFIC_CONTROLLER. Runs the pre-trained models; nothing is trained at request time.

**Request** `{"horizon_minutes": 15 | 30 | 60}` (default 60). Other values → **422 `UNSUPPORTED_FORECAST_HORIZON`**.

**Data rule.** The segment's readings from the last ~75 minutes are resampled to twelve 5-minute steps ending at the newest reading (each reading goes to the nearest step). The newest reading must be at most `FORECAST_MAX_READING_AGE_MINUTES` (15) old; the newest and oldest steps must have data, and at most two interior steps may be empty (interpolated). Otherwise → **422 `INSUFFICIENT_READINGS`** with the reason. No prediction record is created in that case.

**201** — a prediction:
```json
{
  "id": "...", "segment_id": "...", "status": "COMPLETED",
  "horizon_minutes": 30, "prediction_for": "2026-11-30T10:45:00Z",
  "predicted_congestion_level": "MODERATE", "predicted_vehicle_count": 210,
  "predicted_avg_speed_kmh": 31.4, "confidence_score": 0.74,
  "model_version": "rf-speed-h30-v1",
  "requested_at": "2026-11-30T10:15:02Z", "completed_at": "2026-11-30T10:15:02Z"
}
```
- `predicted_congestion_level` is the predicted speed relative to the speed limit, the same rule at every horizon.
- `confidence_score` is the agreement between the random forest's trees for this input (1 = all trees agree). It is **not** a calibrated probability.
- The models were trained on the PeMS08 freeway dataset; treat urban forecasts as indicative.

**Other errors:** `404 SEGMENT_NOT_FOUND`; **503 `FORECAST_UNAVAILABLE`** when the models are not loaded. An unexpected model error returns a `FAILED` prediction.

### `GET /api/v1/predictions`

List traffic predictions. Accessible by any authenticated user.

**Query Parameters**
| Parameter | Type | Description |
|-----------|------|-------------|
| `segment_id` | UUID | Filter predictions for a specific segment |
| `status` | string | Filter by `PENDING`, `COMPLETED`, or `FAILED` |
| `skip` | int | Pagination offset (default: 0) |
| `limit` | int | Pagination limit (default: 100) |

**Response 200 — OK**
```json
[
  {
    "id": "880e8400-e29b-41d4-a716-446655440003",
    "segment_id": "660e8400-e29b-41d4-a716-446655440001",
    "prediction_for": "2025-01-15T11:30:00+00:00",
    "horizon_minutes": 60,
    "model_version": "v1.2.0",
    "status": "PENDING",
    "predicted_congestion_level": null,
    "predicted_vehicle_count": null,
    "predicted_avg_speed_kmh": null,
    "confidence_score": null,
    "created_at": "2025-01-15T10:30:00+00:00",
    "updated_at": "2025-01-15T10:30:00+00:00"
  }
]
```

---

### `POST /api/v1/predictions`

Request a new traffic prediction. Requires `ADMIN` or `TRAFFIC_CONTROLLER` role.

**Request Body**
```json
{
  "segment_id": "660e8400-e29b-41d4-a716-446655440001",
  "prediction_for": "2025-01-15T11:30:00+00:00",
  "horizon_minutes": 60,
  "model_version": "v1.2.0"
}
```

**Response 201 — Created**
Returns the created prediction object with status `PENDING`.

---

### `GET /api/v1/predictions/{prediction_id}`

Get a specific traffic prediction. Accessible by any authenticated user.

**Response 200 — OK**
```json
{
  "id": "880e8400-e29b-41d4-a716-446655440003",
  "segment_id": "660e8400-e29b-41d4-a716-446655440001",
  "prediction_for": "2025-01-15T11:30:00+00:00",
  "horizon_minutes": 60,
  "model_version": "v1.2.0",
  "status": "PENDING",
  "predicted_congestion_level": null,
  "predicted_vehicle_count": null,
  "predicted_avg_speed_kmh": null,
  "confidence_score": null,
  "created_at": "2025-01-15T10:30:00+00:00",
  "updated_at": "2025-01-15T10:30:00+00:00"
}
```

**Error Responses**
- `404 Not Found`: Prediction does not exist or was soft-deleted.

---

### `GET /api/v1/predictions/segment/{segment_id}/upcoming`

Get upcoming PENDING or COMPLETED predictions for a segment. Accessible by any authenticated user.

**Response 200 — OK**
```json
[
  {
    "id": "880e8400-e29b-41d4-a716-446655440003",
    "segment_id": "660e8400-e29b-41d4-a716-446655440001",
    "prediction_for": "2025-01-15T11:30:00+00:00",
    "horizon_minutes": 60,
    "model_version": "v1.2.0",
    "status": "PENDING",
    "predicted_congestion_level": null,
    "predicted_vehicle_count": null,
    "predicted_avg_speed_kmh": null,
    "confidence_score": null,
    "created_at": "2025-01-15T10:30:00+00:00",
    "updated_at": "2025-01-15T10:30:00+00:00"
  }
]
```

---

### `PATCH /api/v1/predictions/{prediction_id}/complete`

Submit the result of a traffic prediction model. Requires `ADMIN` or `TRAFFIC_CONTROLLER` role.

**Request Body**
```json
{
  "predicted_congestion_level": "HEAVY",
  "predicted_vehicle_count": 120,
  "predicted_avg_speed_kmh": 35.5,
  "confidence_score": 0.85
}
```

**Response 200 — OK**
Returns the updated prediction with status `COMPLETED`.

---

### `PATCH /api/v1/predictions/{prediction_id}/fail`

Mark a pending prediction as FAILED. Requires `ADMIN` or `TRAFFIC_CONTROLLER` role.

**Response 200 — OK**
Returns the updated prediction with status `FAILED`.

---

### `DELETE /api/v1/predictions/{prediction_id}`

Soft-delete a prediction. Requires `ADMIN` role.

**Response 204 — No Content**
Successfully deleted.

**Error Responses**
- `404 Not Found`: Prediction does not exist or was already soft-deleted.

---


## Module 6 — Routes

Any signed-in user may read; ADMIN manages routes. Field-level schemas: `API_ENDPOINTS.md`.

### `GET /api/v1/routes/compare`
Query: repeated `route_ids` (1–10), e.g. `?route_ids=<uuid>&route_ids=<uuid>`; 11 or more → 422.
Response: `{"recommended_route_id": "...", "routes": [{"route_id", "route_name", "origin_name", "destination_name", "total_distance_km", "estimated_travel_minutes", "worst_congestion_level", "segments_with_readings", "segment_count", "rank", "is_recommended", "recommendation_reason"}]}`. Score = travel minutes + 5 min per congestion rank of the worst segment.

### `GET /api/v1/routes/{route_id}/estimate`
`{"route_id", "route_name", "total_distance_km", "estimated_travel_minutes", "worst_congestion_level", "segments_with_readings", "segment_count", "segment_estimates": [{"segment_id", "segment_name", "length_km", "speed_used_kmh", "estimated_minutes", "data_source"}]}`.
`data_source` is `reading` (latest live speed), `maps_provider` (free-flow time from the maps provider; only when `MAPS_ROUTING_ENABLED=true` and the segment has no reading) or `speed_limit`.

### `GET /api/v1/routes`, `GET /api/v1/routes/{route_id}`
The detail includes `route_segments` (ordered by `sequence_order`).

### `GET /api/v1/routes/{route_id}/traffic`
`{"route_id", "route_name", "worst_congestion_level", "segment_count", "segments_with_readings", "segment_traffic": [{"segment_id", "congestion_level", "vehicle_count", "average_speed_kmh", "recorded_at"}]}`.

### `POST /api/v1/routes` (ADMIN)
`{"name", "origin_name", "destination_name", "total_distance_km"}`. Once segments are added, `total_distance_km` follows the sum of the member segments' lengths.

### `PUT /api/v1/routes/{route_id}` (ADMIN)
Any subset of `name`, `origin_name`, `destination_name`, `total_distance_km`, `is_active`.

### `POST /api/v1/routes/{route_id}/segments` (ADMIN)
`{"segment_id": "...", "sequence_order": 1}`.
- **409** if the `sequence_order` is taken or the segment is already in the route.
- **422 `ROUTE_NOT_CONTIGUOUS`** when `ROUTE_CONTIGUITY_MAX_GAP_KM` is set and the segment does not connect to its neighbours.

### `DELETE /api/v1/routes/{route_id}/segments/{segment_id}` (ADMIN)
Removes the traffic segment `segment_id` (not an association id) from the route. `404 SEGMENT_NOT_IN_ROUTE`.

### `DELETE /api/v1/routes/{route_id}` (ADMIN)
Soft delete.

---

## Module 7 — Analytics

Exact shapes: `API_ENDPOINTS.md`. Time-range endpoints validate the range (`ANALYTICS_RANGE_EXCEEDED`, `INVALID_DATE_RANGE`).

| Endpoint | Access | Response |
|---|---|---|
| `GET /analytics/summary` | signed-in | `{total_segments, active_alerts, critical_alerts, congestion_distribution}` |
| `GET /analytics/congestion-heatmap` | signed-in | `[{segment_id, congestion_level, vehicle_count, average_speed_kmh, recorded_at, start_latitude, start_longitude, end_latitude, end_longitude}]` (latest reading per segment) |
| `GET /analytics/peak-hours` | signed-in | `[{hour, avg_vehicle_count, avg_speed_kmh}]` |
| `GET /analytics/segments/{id}/history` | signed-in | `[{bucket_start, avg_vehicle_count, avg_speed_kmh, reading_count}]` |
| `GET /analytics/segments/{id}/trends` | ADMIN, TRAFFIC_CONTROLLER | `{segment_id, hourly_trends: [{hour_of_day, current_avg_vehicle_count, prior_avg_vehicle_count, delta_percent, trend_direction}]}` (last 7 days vs prior 7, per UTC hour) |
| `GET /analytics/predictions` | ADMIN, TRAFFIC_CONTROLLER | `{total_predictions, completed, failed, pending, completion_rate, predictions: [...]}` |
| `GET /analytics/reports?from_dt&to_dt` | ADMIN, TRAFFIC_CONTROLLER | `{report_from, report_to, active_segment_count, active_alerts_by_severity, congestion_distribution, prediction_completion_rate, busiest_hour}` |
| `GET /analytics/ai-report?from_dt&to_dt` | ADMIN, TRAFFIC_CONTROLLER | `{generated_at, report_from, report_to, active_segment_count, congestion_distribution, active_alerts_by_severity, total_predictions, prediction_completion_rate, trend_distribution, insights: [TrafficInsightRead]}` (top 10 segments by active CRITICAL/HIGH alerts, then current congestion) |

---

## Module 8 — Notifications and Incidents

### `GET /api/v1/notifications/me`
Signed-in user; only their own notifications. Query: `skip`, `limit` (1–200, default 100).
Items: `{"id", "recipient_user_id", "alert_id", "title", "message", "status": "PENDING" | "SENT" | "FAILED", "read_at", "created_at", "updated_at"}`; `read_at` is null until read.

Notifications go to every active ADMIN and TRAFFIC_CONTROLLER when an alert is **created**, **escalated** (severity raised) or **updated** (incident report with changed content). Each distinct event notifies each recipient once; replays are no-ops (unique `(recipient, event_key)`).

### `PATCH /api/v1/notifications/{notification_id}/read`
Marks one of the caller's notifications as read; another user's notification → 404.

### `POST /api/v1/incidents` (ADMIN, TRAFFIC_CONTROLLER)
```json
{
  "segment_id": "...",
  "title": "Multi-vehicle collision, northbound",
  "description": "2 cars, right lane blocked",
  "incident_type": "ACCIDENT",
  "severity": "HIGH"
}
```
`title` is 5–200 characters. `incident_type` is an alert type (`CONGESTION`, `ACCIDENT`, `WEATHER`, `ROAD_CLOSURE`, `EMERGENCY`, `ROADWORKS`).

Reporting the same type on a segment with an active alert of that type updates that alert (and notifies) instead of creating a duplicate. An identical re-report is a no-op.

**201** `{"status": "success", "message": "Incident processed"}`.

---

## Module 9 — Insights

### `GET /api/v1/insights/segment/{segment_id}`
**ADMIN, TRAFFIC_CONTROLLER only** (public users get 403; the dashboard does not call it for them).

The insight is deterministic and rule-based (no LLM). It combines the latest reading, the trend of the current UTC hour (or the most recent hour with data), **active** alerts, upcoming completed predictions and alternative routes.

```json
{
  "segment_id": "...",
  "insight_type": "PREDICTIVE_WARNING",
  "risk_level": "HIGH",
  "title": "Worsening Congestion",
  "recommendation": "Prioritize monitoring of this segment; congestion is heavy and increasing.",
  "evidence": ["Current traffic condition is HEAVY.", "Traffic trend for the current hour (08:00 UTC, last 7 days vs prior 7 days) is INCREASING."],
  "generated_at": "2026-11-30T08:12:00Z"
}
```
- `insight_type`: `PREDICTIVE_WARNING`, `REROUTE_RECOMMENDATION`, `CONGESTION_RISK`, `TRAFFIC_TREND`, `INCIDENT_RISK`, `INSUFFICIENT_DATA`.
- `risk_level`: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.

---

## Standard Error Envelope

All error responses use this consistent JSON structure:

```json
{
  "detail": "Human-readable description of what went wrong",
  "error_code": "MACHINE_READABLE_ERROR_CODE",
  "request_id": "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
}
```

Validation errors (422) include an `errors` array:

```json
{
  "detail": "Request validation failed.",
  "error_code": "VALIDATION_ERROR",
  "request_id": "...",
  "errors": [
    {
      "field": "body -> password",
      "message": "Password must contain at least one letter and one digit.",
      "type": "value_error"
    }
  ]
}
```

---

## Interactive Documentation

- **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **OpenAPI JSON:** [http://localhost:8000/api/v1/openapi.json](http://localhost:8000/api/v1/openapi.json)

Click the **Authorize 🔒** button in Swagger UI and paste your Bearer token to test protected endpoints.

These endpoints are served only outside production by default. With `APP_ENV=production` they return `404` unless `API_DOCS_ENABLED=true` is set explicitly.
