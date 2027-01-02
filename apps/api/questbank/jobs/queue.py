import logging
import random
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, Text, func, or_, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from questbank.db import Base

log = logging.getLogger("questbank.jobs")
MAX_ATTEMPTS = 5
LEASE = timedelta(minutes=5)
Handler = Callable[[Session, dict[str, Any]], None]


class JobRow(Base):
    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_status_run_at", "status", "run_at"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    kind: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, server_default="ready")
    run_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


def enqueue(
    db: Session, kind: str, payload: dict[str, Any], run_at: datetime | None = None
) -> None:
    """No commit here: the job is saved with the change that caused it."""
    db.add(JobRow(kind=kind, payload=payload, run_at=run_at))


def backoff(attempt: int) -> timedelta:
    """2, 4, 8, 16 seconds, plus up to 50% jitter so retries spread out."""
    return timedelta(seconds=2**attempt * random.uniform(1, 1.5))


def claim(db: Session, now: datetime) -> JobRow | None:
    """Take one job nobody else holds. An expired lease means a worker died."""
    job = db.scalar(
        select(JobRow)
        .where(
            or_(
                (JobRow.status == "ready") & (JobRow.run_at <= now),
                (JobRow.status == "running") & (JobRow.locked_until < now),
            )
        )
        .order_by(JobRow.run_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job is not None:
        if job.attempts >= MAX_ATTEMPTS:
            # It was running five times, and each time the worker died with it
            job.status, job.last_error = "dead", "the worker died"
            log.error("job dead", extra={"fields": {"job": str(job.id)}})
            db.commit()
            return claim(db, now)
        job.status = "running"
        job.attempts += 1
        job.locked_until = now + LEASE
    db.commit()  # the lease now protects the job, not the row lock
    return job


def run_one(
    sessions: sessionmaker[Session],
    handlers: dict[str, Handler],
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> bool:
    """Claim and run one job. False means the queue is empty."""
    with sessions() as db:
        job = claim(db, now())
        if job is None:
            return False
        try:
            handlers[job.kind](db, job.payload)
            job.status = "done"  # commits together with the handler's writes
            db.commit()
        except Exception as exc:
            db.rollback()  # whatever the handler wrote is gone
            log.warning("job failed", exc_info=exc)
            job.last_error = repr(exc)
            if job.attempts >= MAX_ATTEMPTS:
                job.status = "dead"
                log.error("job dead", extra={"fields": {"job": str(job.id)}})
            else:
                job.status = "ready"
                job.run_at = now() + backoff(job.attempts)
            db.commit()
        return True
