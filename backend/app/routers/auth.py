"""
app/routers/auth.py

HTTP routes for authentication endpoints.
Thin layer — delegates all business logic to services.

Routes:
    POST /api/v1/auth/register  — Register a new account
    POST /api/v1/auth/login     — Login and receive a JWT
    POST /api/v1/auth/logout    — Acknowledge logout (stateless JWT)

Login and register are rate limited (429 + Retry-After, AUDIT-015).
"""
from fastapi import APIRouter, Depends, Request, status

from app.core.exceptions import InvalidCredentialsError, RateLimitExceededError
from app.dependencies.auth import get_auth_service, get_rate_limiter
from app.schemas.auth import (
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.user import UserRead
from app.services.auth_service import AuthService
from app.services.rate_limiter import (
    RateLimiter,
    client_ip,
    login_email_global_failure_rule,
    login_email_ip_failure_rule,
    login_ip_rule,
    normalise_email,
    register_ip_rule,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    description=(
        "Create a new account with the given credentials. "
        "Returns the created user profile (password excluded). "
        "Defaults all new accounts to the PUBLIC_USER role."
    ),
)
async def register(
    request: Request,
    data: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> UserRead:
    # AUDIT-015: every registration attempt counts against the client IP.
    await limiter.enforce(register_ip_rule(), client_ip(request))
    user = await service.register(data)
    return UserRead.model_validate(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Login and obtain a JWT access token",
    description=(
        "Authenticate with email and password. "
        "Returns a Bearer JWT access token valid for the configured duration. "
        "Include this token in the `Authorization: Bearer <token>` header for protected routes."
    ),
)
async def login(
    request: Request,
    data: LoginRequest,
    service: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> TokenResponse:
    # AUDIT-015: every attempt counts per client IP (credential stuffing);
    # failed attempts count per email (password guessing). Both reset after
    # their window, so legitimate users are never locked out permanently.
    email = normalise_email(data.email)
    ip = client_ip(request)
    await limiter.enforce(login_ip_rule(), ip)
    # Failure budgets are reserved before the password is checked and refunded
    # on success, so parallel guesses cannot slip past them.
    per_pair = await limiter.reserve(login_email_ip_failure_rule(), f"{email}|{ip}")
    try:
        per_email = await limiter.reserve(login_email_global_failure_rule(), email)
    except RateLimitExceededError:
        await limiter.refund_after_error(per_pair)  # rejected before any password check
        raise
    try:
        token = await service.login(data.email, data.password)
    except InvalidCredentialsError:
        raise  # the reserved units stay consumed: this was a failed attempt
    except Exception:
        # Not a wrong password (e.g. inactive account, database error): do not charge the budget.
        await limiter.refund_after_error(per_pair, per_email)
        raise
    await limiter.refund(per_pair)
    await limiter.refund(per_email)
    return token


@router.post(
    "/logout",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Logout (client-side token discard)",
    description=(
        "Acknowledges a logout request. "
        "The client must discard its token; logout itself does not revoke it. "
        "All of a user's tokens are revoked server-side when they change their password "
        "or an administrator deactivates the account (token version, AUDIT-016)."
    ),
)
async def logout() -> LogoutResponse:
    return LogoutResponse(message="Successfully logged out.")
