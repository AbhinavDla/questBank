from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from questbank.db import Base


class VerificationRow(Base):
    """Every check-in that was judged, accepted or not, with the reasons."""

    __tablename__ = "verifications"
    __table_args__ = (
        CheckConstraint(
            "status IN ('checking', 'accepted', 'rejected', 'pending_review')",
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
    photo_key: Mapped[str | None] = mapped_column(Text)  # empty once it's deleted
    # Code and place were right, and only Claude said no
    can_appeal: Mapped[bool] = mapped_column(server_default="false")
    # For a photo check: what it is compared with
    challenge_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("verification_challenges.id")
    )
    calibration_id: Mapped[UUID | None] = mapped_column(ForeignKey("calibrations.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class TimerRunRow(Base):
    """How long a timer has run, by our clock. The rules are in timer.py."""

    __tablename__ = "timer_runs"

    occurrence_id: Mapped[UUID] = mapped_column(
        ForeignKey("quest_occurrences.id", ondelete="CASCADE"), primary_key=True
    )
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    counted_seconds: Mapped[int]
    photo_moments: Mapped[list[int]] = mapped_column(JSONB)
    photos_taken: Mapped[int]
    photo_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CalibrationRow(Base):
    """What your place looks like, and where it is. The newest active one counts."""

    __tablename__ = "calibrations"
    __table_args__ = (Index("ix_calibrations_newest", "quest_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    quest_id: Mapped[UUID] = mapped_column(ForeignKey("quests.id", ondelete="CASCADE"))
    photo_key: Mapped[str] = mapped_column(Text)
    latitude: Mapped[float]
    longitude: Mapped[float]
    # The first one works at once. A new one waits a day, so that nobody moves
    # their "gym" to the sofa on the evening they don't feel like going.
    active_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )


class ChallengeRow(Base):
    """A code that didn't exist two minutes ago, so an old photo can't show it."""

    __tablename__ = "verification_challenges"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    occurrence_id: Mapped[UUID] = mapped_column(
        ForeignKey("quest_occurrences.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(Text)
    instruction: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
