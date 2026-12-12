"""
app/services/user_service.py

Business logic for user management (profile viewing and editing).

UserService is intentionally thin because most user operations are
simple CRUD with minimal business rules at this stage.
As the system grows, password policies, email change flows, and
admin operations can be added here without touching routers.
"""
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from app.core.exceptions import AdminBootstrapError, LastActiveAdminError, UserNotFoundError, InvalidCurrentPasswordError
from app.core.logging import get_logger
from app.core.security import hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserUpdate

logger = get_logger(__name__)


class BootstrapOutcome(str, Enum):
    """Result of an initial-administrator bootstrap attempt."""

    CREATED = "CREATED"
    PROMOTED = "PROMOTED"
    ALREADY_ADMIN = "ALREADY_ADMIN"


@dataclass(frozen=True)
class BootstrapResult:
    user: User
    outcome: BootstrapOutcome


class UserService:
    """Service for user profile management operations."""

    def __init__(self, user_repo: UserRepository) -> None:
        self._repo = user_repo

    async def get_profile(self, user: User) -> User:
        """
        Return the authenticated user's profile.

        Currently a pass-through, but allows business logic to be inserted
        (e.g. activity tracking, audit logging) without changing the router.

        Args:
            user: The already-authenticated User instance from Depends.

        Returns:
            The User ORM instance (to be serialized by the router).
        """
        logger.debug("Profile fetched | id=%s", user.id)
        return user

    async def update_profile(self, user: User, data: UserUpdate) -> User:
        """
        Update the authenticated user's mutable profile fields.

        Only non-None fields in `data` are written to the database.
        Password is hashed before storage if provided.

        Args:
            user: The authenticated User instance.
            data: Validated update payload (all fields optional).

        Returns:
            The updated User ORM instance.
        """
        update_fields: dict[str, object] = {}

        if data.full_name is not None:
            update_fields["full_name"] = data.full_name

        if data.password is not None:
            # The schema guarantees current_password is present (AUDIT-016).
            if not verify_password(data.current_password or "", user.hashed_password):
                logger.warning("Password change rejected: wrong current password | id=%s", user.id)
                raise InvalidCurrentPasswordError()
            update_fields["hashed_password"] = hash_password(data.password)
            # Revoke every token issued before the change, including this session's.
            await self._repo.increment_token_version(user)
            logger.info("Password changed; existing tokens revoked | id=%s", user.id)

        if not update_fields:
            logger.debug("No update fields provided | id=%s", user.id)
            return user

        updated_user = await self._repo.update(user, **update_fields)
        logger.info("Profile updated | id=%s | fields=%s", user.id, list(update_fields.keys()))
        return updated_user

    # ─── Admin user management (AUDIT-002) ─────────────────────────────────

    async def list_users(
        self,
        *,
        skip: int = 0,
        limit: int = 50,
        role: UserRole | None = None,
        is_active: bool | None = None,
    ) -> Sequence[User]:
        """Return a page of users (ADMIN use only; enforced by the router)."""
        return await self._repo.get_all(skip=skip, limit=limit, role=role, is_active=is_active)

    async def get_user(self, user_id: uuid.UUID) -> User:
        """Return a user by id or raise UserNotFoundError."""
        user = await self._repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError(str(user_id))
        return user

    async def change_role(self, actor: User, user_id: uuid.UUID, new_role: UserRole) -> User:
        """
        Change a user's role.

        Demoting the last active ADMIN is rejected with LastActiveAdminError.
        """
        user = await self.get_user(user_id)
        if user.role == new_role:
            return user
        if user.role == UserRole.ADMIN and user.is_active and new_role != UserRole.ADMIN:
            await self._ensure_another_active_admin(user.id)

        previous = user.role
        updated = await self._repo.update(user, role=new_role)
        logger.info(
            "User role changed | actor=%s | user=%s | from=%s | to=%s",
            actor.id, user.id, previous, new_role,
        )
        return updated

    async def set_active_status(self, actor: User, user_id: uuid.UUID, is_active: bool) -> User:
        """
        Activate or deactivate an account.

        Deactivating the last active ADMIN is rejected with LastActiveAdminError.
        Deactivated users are rejected on their next request by get_current_user.
        """
        user = await self.get_user(user_id)
        if user.is_active == is_active:
            return user
        if not is_active and user.role == UserRole.ADMIN:
            await self._ensure_another_active_admin(user.id)

        if not is_active:
            # Revoke outstanding tokens so reactivation does not revive them (AUDIT-016).
            await self._repo.increment_token_version(user)
        updated = await self._repo.update(user, is_active=is_active)
        logger.info(
            "User status changed | actor=%s | user=%s | is_active=%s",
            actor.id, user.id, is_active,
        )
        return updated

    async def _ensure_another_active_admin(self, excluding_user_id: uuid.UUID) -> None:
        active_admin_ids = await self._repo.lock_active_admin_ids()
        if not any(admin_id != excluding_user_id for admin_id in active_admin_ids):
            raise LastActiveAdminError()

    # ─── Initial administrator bootstrap (AUDIT-002) ───────────────────────

    async def bootstrap_admin(
        self,
        *,
        email: str,
        full_name: str,
        password: str,
        promote_existing: bool = False,
    ) -> BootstrapResult:
        """
        Create (or explicitly promote) the first ADMIN account.

        Rules:
          - Re-running for an email that is already an active ADMIN is a no-op.
          - Bootstrap is refused once ANY active ADMIN exists; further admins
            must be granted through the ADMIN-only user-management API.
          - An existing non-admin account is never promoted implicitly: the
            caller must pass promote_existing=True AND that account's current
            password.
        Validation of email/password format is the caller's responsibility
        (the CLI reuses RegisterRequest).
        """
        existing = await self._repo.get_by_email(email)
        if existing is not None and existing.role == UserRole.ADMIN and existing.is_active:
            return BootstrapResult(existing, BootstrapOutcome.ALREADY_ADMIN)

        if await self._repo.lock_active_admin_ids():
            raise AdminBootstrapError(
                "An active administrator already exists. Bootstrap only runs on a system "
                "without an active ADMIN; grant additional roles through the ADMIN "
                "user-management API (PATCH /api/v1/users/{user_id}/role)."
            )

        if existing is not None:
            if not promote_existing:
                raise AdminBootstrapError(
                    "A user with this email already exists. Re-run with --promote-existing "
                    "and that account's current password to promote it explicitly."
                )
            if not verify_password(password, existing.hashed_password):
                raise AdminBootstrapError(
                    "The supplied password does not match the existing account; it was not promoted."
                )
            promoted = await self._repo.update(existing, role=UserRole.ADMIN, is_active=True)
            logger.warning("Bootstrap: existing account promoted to ADMIN | id=%s", promoted.id)
            return BootstrapResult(promoted, BootstrapOutcome.PROMOTED)

        created = await self._repo.create(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            role=UserRole.ADMIN,
        )
        logger.warning("Bootstrap: initial ADMIN account created | id=%s", created.id)
        return BootstrapResult(created, BootstrapOutcome.CREATED)
