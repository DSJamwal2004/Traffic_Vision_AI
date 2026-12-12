"""
app/models/job_lease.py

Ownership lease for singleton background jobs (AUDIT-009).

Exactly one process may own a job (e.g. the traffic simulation) at a time.
Ownership is claimed and renewed with a single conditional UPDATE, so it is
atomic on PostgreSQL and SQLite and works across workers, containers and
replicas that share the database. A crashed owner's lease simply expires.
"""
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class BackgroundJobLease(Base):
    """One row per singleton job."""

    __tablename__ = "background_job_leases"

    job_name: Mapped[str] = mapped_column(String(100), primary_key=True)
    owner_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    acquired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"<BackgroundJobLease job={self.job_name} owner={self.owner_id} expires={self.expires_at}>"
