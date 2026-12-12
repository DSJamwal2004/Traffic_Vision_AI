"""
app/repositories/notification_repository.py

Data access layer for the Notification entity.
"""
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.notification import Notification, NotificationStatus

logger = get_logger(__name__)


class NotificationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, notification_id: uuid.UUID) -> Notification | None:
        result = await self._db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def get_by_user(
        self,
        user_id: uuid.UUID,
        *,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Notification]:
        query = (
            select(Notification)
            .where(
                Notification.recipient_user_id == user_id,
                Notification.deleted_at.is_(None)
            )
            .order_by(Notification.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self._db.execute(query)
        return result.scalars().all()
        
    async def flush(self) -> None:
        await self._db.flush()

    @property
    def transaction_usable(self) -> bool:
        """False once the session needs a rollback (e.g. the connection was lost)."""
        return self._db.is_active

    def savepoint(self):  # noqa: ANN201
        """Nested transaction (SAVEPOINT) on the repository's session."""
        return self._db.begin_nested()

    async def create_if_absent(
        self,
        *,
        recipient_user_id: uuid.UUID,
        alert_id: uuid.UUID,
        event_key: str,
        title: str,
        message: str,
    ) -> Notification | None:
        """
        Insert a notification unless (recipient, event_key) already exists.

        Uses INSERT ... ON CONFLICT DO NOTHING so concurrent processing of the
        same event cannot create duplicates or abort the transaction.
        Returns the new row, or None if it already existed.
        """
        dialect = self._db.bind.dialect.name
        insert_fn = {"postgresql": pg_insert, "sqlite": sqlite_insert}.get(dialect)
        values = {
            "id": uuid.uuid4(),
            "recipient_user_id": recipient_user_id,
            "alert_id": alert_id,
            "event_key": event_key,
            "title": title,
            "message": message,
            "status": NotificationStatus.PENDING,
        }
        if insert_fn is None:  # pragma: no cover - other dialects: check-then-insert
            existing = await self._db.execute(
                select(Notification.id).where(
                    Notification.recipient_user_id == recipient_user_id,
                    Notification.event_key == event_key,
                )
            )
            if existing.scalar_one_or_none() is not None:
                return None
            await self._db.execute(insert(Notification).values(**values))
            new_id = values["id"]
        else:
            result = await self._db.execute(
                insert_fn(Notification)
                .values(**values)
                .on_conflict_do_nothing(index_elements=["recipient_user_id", "event_key"])
                .returning(Notification.id)
            )
            new_id = result.scalar_one_or_none()
            if new_id is None:
                return None
        notification = await self._db.get(Notification, new_id)
        logger.info("Notification created | id=%s recipient=%s event=%s", new_id, recipient_user_id, event_key)
        return notification

    async def create(
        self,
        *,
        recipient_user_id: uuid.UUID,
        alert_id: uuid.UUID,
        title: str,
        message: str,
        status: NotificationStatus = NotificationStatus.PENDING,
    ) -> Notification:
        notification = Notification(
            recipient_user_id=recipient_user_id,
            alert_id=alert_id,
            title=title,
            message=message,
            status=status,
        )
        self._db.add(notification)
        await self._db.flush()
        await self._db.refresh(notification)
        logger.info("Notification created | id=%s recipient=%s", notification.id, recipient_user_id)
        return notification

    async def update(self, notification: Notification, **fields: object) -> Notification:
        for field, value in fields.items():
            setattr(notification, field, value)
        self._db.add(notification)
        await self._db.flush()
        await self._db.refresh(notification)
        logger.info("Notification updated | id=%s", notification.id)
        return notification

    async def soft_delete(self, notification: Notification) -> None:
        now = datetime.now(UTC)
        notification.deleted_at = now
        notification.updated_at = now
        self._db.add(notification)
        await self._db.flush()
        logger.warning("Notification soft-deleted | id=%s", notification.id)
