from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, Text, delete, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from questbank.db import Base
from questbank.errors import AppError

MAX_FAILURES = 5
WINDOW = timedelta(minutes=15)


class TooManyAttempts(AppError):
    status_code = 429
    code = "too_many_attempts"
    message = "Too many attempts. Try again later"


class LoginFailureRow(Base):
    __tablename__ = "login_failures"
    __table_args__ = (Index("ix_login_failures_email_at", "email", "failed_at"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(Text)
    failed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LoginLimiter:
    def __init__(self, db: Session, now: Callable[[], datetime]) -> None:
        self._db = db
        self._now = now

    def check(self, email: str) -> None:
        """Raise 429 if this email has 5 failures in the last 15 minutes."""
        now = self._now()
        recent = (
            LoginFailureRow.email == email.strip().lower(),
            LoginFailureRow.failed_at > now - WINDOW,
        )
        count, oldest = self._db.execute(
            select(func.count(), func.min(LoginFailureRow.failed_at)).where(*recent)
        ).one()
        if count >= MAX_FAILURES:
            wait = int((oldest + WINDOW - now).total_seconds()) + 1
            raise TooManyAttempts(headers={"Retry-After": str(wait)})

    def record_failure(self, email: str) -> None:
        self._db.add(
            LoginFailureRow(email=email.strip().lower(), failed_at=self._now())
        )
        self._db.commit()  # must survive the 401 that is about to be raised

    def clear(self, email: str) -> None:
        self._db.execute(
            delete(LoginFailureRow).where(
                LoginFailureRow.email == email.strip().lower()
            )
        )
