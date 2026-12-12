# Authentication — TrafficVision AI

## Overview

The authentication system uses **stateless JWT Bearer tokens** signed with HMAC-SHA256 (HS256). All token operations are handled by `app/core/security.py` — a pure Python module with no FastAPI or database dependencies.

---

## Token Format

```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### JWT Payload Structure

```json
{
  "sub": "550e8400-e29b-41d4-a716-446655440000",   // User UUID
  "iat": 1704067200,                                  // Issued At (Unix timestamp)
  "exp": 1704068800,                                  // Expires At (Unix timestamp)
  "role": "PUBLIC_USER",                              // UserRole enum value
  "email": "jane@example.com",                        // User email
  "tv": 0                                             // Token version (revocation)
}
```

| Claim | Type | Description |
|-------|------|-------------|
| `sub` | string | User UUID (primary key) |
| `iat` | integer | Unix timestamp of token creation |
| `exp` | integer | Unix timestamp of token expiry |
| `role` | string | RBAC role (ADMIN / TRAFFIC_CONTROLLER / PUBLIC_USER) |
| `email` | string | User email address |
| `tv` | integer | `users.token_version` when the token was issued (AUDIT-016) |

The `role` claim is informational. Authorization always uses the role stored in the database, so a role change applies to existing tokens on their next request.

### Token revocation (AUDIT-016)
`users.token_version` is incremented when the user changes their password or an administrator deactivates the account. `get_current_user` rejects any token whose `tv` differs from the stored version with `401`. Tokens issued before this feature have no `tv` claim and are accepted only while the version is still 0. Reactivating an account does not bring old tokens back.

Logout remains client-side (the token is discarded). Revoking all sessions on logout would sign the user out on every device; it is listed under future enhancements.

---

## Password Security

- Algorithm: **bcrypt** (via passlib)
- Work factor: **12 rounds** (adjustable via `bcrypt__rounds` in `CryptContext`)
- Salts are random and unique per hash
- Passwords are NEVER stored, logged, or returned in API responses

- **72-byte limit:** bcrypt only uses the first 72 bytes. Registration and password changes reject passwords over 72 bytes UTF-8 (`422`) instead of silently truncating them. Login does not apply this check, so existing accounts are unaffected.
- **Password change** (`PUT /users/me`) requires `current_password`. A wrong value returns `400 INVALID_CURRENT_PASSWORD`, which does not log the session out. Success revokes every existing token, including the caller's.

### Timing Attack Prevention

When the email is unknown, login verifies the submitted password against a dummy bcrypt hash created with the same settings. The work done is therefore the same as for a wrong password, and both cases return the same `401` message (AUDIT-016):

```python
user = await self._repo.get_by_email(email)
if user is None:
    verify_password_against_dummy(password)   # equalise timing
    raise InvalidCredentialsError()
if not verify_password(password, user.hashed_password):
    raise InvalidCredentialsError()
```

### Token storage in the browser
The SPA keeps the access token in `localStorage` and sends it as a Bearer header. An httpOnly cookie would hide the token from injected scripts, but it requires CSRF protection, credentialed CORS and cookie configuration across the separate frontend and API origins. That migration is out of scope and should not be done half-way. The chosen mitigation is a strict Content-Security-Policy (`script-src 'self'`, no inline scripts or `eval`; see `frontend/vercel.json`) together with short token lifetimes and server-side revocation. Residual risk: script injection from an allowed origin could still read the token, so keep dependencies audited.

---

## Role-Based Access Control

### UserRole Enum

```python
class UserRole(str, Enum):
    ADMIN             = "ADMIN"
    TRAFFIC_CONTROLLER = "TRAFFIC_CONTROLLER"
    PUBLIC_USER       = "PUBLIC_USER"
```

### Protecting Routes with `require_role`

```python
from app.dependencies.auth import require_role
from app.models.user import UserRole

# Single role
@router.delete("/resource/{id}", dependencies=[Depends(require_role(UserRole.ADMIN))])
async def delete_resource(...): ...

# Multiple allowed roles
@router.get(
    "/traffic-data",
    dependencies=[Depends(require_role(UserRole.ADMIN, UserRole.TRAFFIC_CONTROLLER))]
)
async def get_traffic(...): ...
```

### Getting the Current User Object

```python
from app.dependencies.auth import get_current_user
from app.models.user import User

@router.get("/my-data")
async def my_data(current_user: User = Depends(get_current_user)):
    # current_user is the fully loaded ORM User instance
    return {"user_id": str(current_user.id), "role": current_user.role}
```

---

## Authentication Dependency Chain

```
HTTPBearer (auto_error=True)
    │ extracts raw token string
    ▼
decode_access_token(token)
    │ raises TokenExpiredError or TokenInvalidError on failure
    ▼
extract sub (UUID string)
    │ raises TokenInvalidError if missing or malformed
    ▼
UserRepository.get_by_id(uuid)
    │ raises UserNotFoundError if no user
    ▼
user.is_active check
    │ raises UserInactiveError if False
    ▼
token version check: payload["tv"] (default 0) == user.token_version
    │ raises TokenRevokedError (401) after a password change or deactivation
    ▼
returns User ORM instance (its role, read from the database, is what require_role checks)
```

---

## Error Responses

All auth errors return a consistent JSON envelope:

```json
{
  "detail": "Human-readable error message",
  "error_code": "MACHINE_READABLE_CODE",
  "request_id": "uuid-for-tracing"
}
```

| Scenario | HTTP Status | error_code |
|----------|-------------|------------|
| No Authorization header | 403 | `HTTP_ERROR` |
| Invalid/tampered JWT | 401 | `UNAUTHORIZED` |
| Expired JWT | 401 | `UNAUTHORIZED` |
| Revoked JWT (password changed / account deactivated since issue) | 401 | `UNAUTHORIZED` |
| User not found | 404 | `NOT_FOUND` |
| Account inactive | 403 | `ACCOUNT_INACTIVE` |
| Insufficient role | 403 | `FORBIDDEN` |
| Wrong password | 401 | `UNAUTHORIZED` |
| Duplicate email | 409 | `CONFLICT` |
| Validation error | 422 | `VALIDATION_ERROR` |
| Wrong current password on password change | 400 | `INVALID_CURRENT_PASSWORD` |
| Too many attempts (login, registration, password change) | 429 | `RATE_LIMITED` (+ `Retry-After`) |

---

## Configuration

All auth settings are managed in `.env`:

```env
JWT_SECRET_KEY=<at least 32 random chars>
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Generate a production-grade secret:
```bash
python -c "import secrets; print(secrets.token_hex(64))"
```

---

## Production Configuration Guards

With `APP_ENV=production` the application refuses to start (`InsecureConfigurationError`) when:

- `JWT_SECRET_KEY` is shorter than 32 characters, contains a documented placeholder/example marker (e.g. `CHANGE_ME`, `<...>`, `example`, `default`, the CI test secret), uses fewer than 10 distinct characters, is a repeated pattern, or has an estimated entropy below 128 bits;
- `ALLOWED_ORIGINS` contains `*`.

The error lists the reasons but never the secret itself, and settings validation errors hide raw input values. Development and staging keep the previous behaviour (minimum length only). Generate a secret with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Also in production: `/docs`, `/redoc` and `/api/v1/openapi.json` are disabled unless `API_DOCS_ENABLED=true`, and SQL statement logging is impossible even if `DEBUG=true`.

CORS uses an explicit origin allow-list with `allow_credentials=False`: authentication travels in the `Authorization: Bearer` header, not in cookies.

---

## Administrator Provisioning

Public registration always creates `PUBLIC_USER`. Privileged roles are granted in two steps:

### 1. Initial administrator (one-time bootstrap)

```bash
cd backend
# Interactive (password prompted twice, not echoed)
python scripts/create_admin.py --email admin@your-org.example --full-name "Platform Admin"

# Non-interactive (password on the first line of stdin — never as an argument)
printf '%s\n' "$ADMIN_PASSWORD" | python scripts/create_admin.py --email admin@your-org.example --password-stdin
```

The script uses the configured `DATABASE_URL`, the standard password hashing and the registration validation rules (valid email, 8–128 characters with a letter and a digit). It never prints passwords, hashes, secrets or the database URL.

| Situation | Result | Exit code |
|---|---|---|
| No active ADMIN, email unused | ADMIN created | 0 |
| Email is already an active ADMIN | Nothing changed (idempotent) | 0 |
| Another active ADMIN exists | Refused — use the API below | 2 |
| Email belongs to a non-admin account | Refused unless `--promote-existing` **and** that account's password are supplied | 2 |
| Invalid email/password, no TTY without `--password-stdin` | Rejected | 1 |

Bootstrap is also permitted when only *deactivated* admins exist (recovery).

### 2. Role and account management (ADMIN only)

`GET /api/v1/users`, `GET /api/v1/users/{id}`, `PATCH /api/v1/users/{id}/role`, `PATCH /api/v1/users/{id}/status` — see `API_REFERENCE.md`. The last active ADMIN cannot be demoted or deactivated (`409 LAST_ACTIVE_ADMIN`). Role and status changes take effect on the user's next request because `get_current_user` reloads the user from the database.

---

## Future Security Enhancements (Not Implemented)

These are intentional design gaps left for the team to implement as needed:

| Feature | Approach |
|---------|---------|
| Per-session logout invalidation | Store JWT `jti` with TTL (token-version revocation already covers password change / deactivation) |
| Refresh tokens | Issue long-lived refresh token alongside access token |
| Email verification | Generate a signed verification URL on register |
| Multi-factor authentication | TOTP via pyotp |
| ~~Rate limiting~~ | Implemented (AUDIT-015): database-backed limits on login, registration and password change; see docs/deployment.md §18 |
| httpOnly-cookie sessions | Requires CSRF tokens + credentialed CORS; see "Token storage in the browser" |
| Password reset | Signed time-limited reset link via email |
