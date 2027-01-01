from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from questbank.db import Base


class VerificationRow(Base):
    """Every check-in that was judged, accepted or not, with the reasons."""

    __tablename__ = "verifications"
    __table_args__ = (
        CheckConstraint(
            "status IN ('accepted', 'rejected', 'pending_review')",
            name="status_allowed",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    occurrence_id: Mapped[UUID] = mapped_column(
        ForeignKey("quest_occurrences.id", ondelete="CASCADE"), index=True
    )
    method: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    reasons: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    evidence: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class TimerRunRow(Base):
    """When a timer began, by our clock. Starting again replaces it."""

    __tablename__ = "timer_runs"

    occurrence_id: Mapped[UUID] = mapped_column(
        ForeignKey("quest_occurrences.id", ondelete="CASCADE"), primary_key=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
