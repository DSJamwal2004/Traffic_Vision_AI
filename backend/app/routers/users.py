"""
app/routers/users.py

HTTP routes for User Management (authenticated users only).

Routes:
    GET   /api/v1/users/me                 — Get current user profile
    PUT   /api/v1/users/me                 — Update current user profile
    GET   /api/v1/users                    — List users            (ADMIN)
    GET   /api/v1/users/{user_id}          — Get a user            (ADMIN)
    PATCH /api/v1/users/{user_id}/role     — Change a user's role  (ADMIN)
    PATCH /api/v1/users/{user_id}/status   — Activate/deactivate   (ADMIN)
"""
import uuid

from fastapi import APIRouter, Depends, Query

from app.core.exceptions import InvalidCurrentPasswordError
from app.dependencies.auth import get_current_user, get_rate_limiter, get_user_service, require_role
from app.models.user import User, UserRole
from app.schemas.user import UserProfile, UserRead, UserRoleUpdate, UserStatusUpdate, UserUpdate
from app.services.rate_limiter import RateLimiter, password_change_failure_rule
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserProfile,
    summary="Get current user profile",
    description=(
        "Returns the full profile of the currently authenticated user. "
        "Requires a valid Bearer JWT in the Authorization header."
    ),
)
async def get_me(
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(get_user_service),
) -> UserProfile:
    user = await service.get_profile(current_user)
    return UserProfile.model_validate(user)


@router.put(
    "/me",
    response_model=UserProfile,
    summary="Update current user profile",
    description=(
        "Update mutable profile fields for the authenticated user. "
        "Only `full_name` and `password` can be changed. "
        "All fields are optional — omit any you don't want to change. "
        "Changing `password` requires `current_password` (400 INVALID_CURRENT_PASSWORD if wrong; "
        "repeated failures return 429) and revokes every existing token, including the "
        "caller's: sign in again afterwards. Requires a valid Bearer JWT."
    ),
)
async def update_me(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(get_user_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> UserProfile:
    if data.password is None:
        return UserProfile.model_validate(await service.update_profile(current_user, data))
    # AUDIT-015/016: a stolen token must not allow unlimited current-password guessing.
    reservation = await limiter.reserve(password_change_failure_rule(), str(current_user.id))
    try:
        user = await service.update_profile(current_user, data)
    except InvalidCurrentPasswordError:
        raise  # a failed attempt keeps its reserved unit
    except Exception:
        await limiter.refund_after_error(reservation)  # rolls back the failed update first
        raise
    await limiter.refund(reservation)
    return UserProfile.model_validate(user)


# ─── ADMIN user management (AUDIT-002) ───────────────────────────────────────
# Declared after /me so that the literal "/me" path is matched first.

@router.get(
    "",
    response_model=list[UserRead],
    summary="List users (ADMIN)",
    description="Paginated user list ordered by creation time. Optional role/is_active filters.",
)
async def list_users(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    role: UserRole | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    service: UserService = Depends(get_user_service),
) -> list[UserRead]:
    users = await service.list_users(skip=skip, limit=limit, role=role, is_active=is_active)
    return [UserRead.model_validate(u) for u in users]


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Get a user (ADMIN)",
)
async def get_user(
    user_id: uuid.UUID,
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    service: UserService = Depends(get_user_service),
) -> UserRead:
    return UserRead.model_validate(await service.get_user(user_id))


@router.patch(
    "/{user_id}/role",
    response_model=UserRead,
    summary="Change a user's role (ADMIN)",
    description="Returns 409 LAST_ACTIVE_ADMIN if this would remove the last active administrator.",
)
async def change_user_role(
    user_id: uuid.UUID,
    data: UserRoleUpdate,
    admin: User = Depends(require_role(UserRole.ADMIN)),
    service: UserService = Depends(get_user_service),
) -> UserRead:
    return UserRead.model_validate(await service.change_role(admin, user_id, data.role))


@router.patch(
    "/{user_id}/status",
    response_model=UserRead,
    summary="Activate or deactivate a user (ADMIN)",
    description="Returns 409 LAST_ACTIVE_ADMIN if this would deactivate the last active administrator.",
)
async def change_user_status(
    user_id: uuid.UUID,
    data: UserStatusUpdate,
    admin: User = Depends(require_role(UserRole.ADMIN)),
    service: UserService = Depends(get_user_service),
) -> UserRead:
    return UserRead.model_validate(await service.set_active_status(admin, user_id, data.is_active))
