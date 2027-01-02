from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from questbank.db import Base


class QuestRow(Base):
    __tablename__ = "quests"
    __table_args__ = (
        CheckConstraint("char_length(title) BETWEEN 1 AND 80", name="title_length"),
        CheckConstraint("cardinality(days_of_week) > 0", name="has_a_day"),
        CheckConstraint(
            "days_of_week <@ ARRAY[1,2,3,4,5,6,7]::smallint[]", name="days_1_to_7"
        ),
        CheckConstraint("target_count > 0", name="target_positive"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(80))
    task_type: Mapped[str] = mapped_column(Text)
    days_of_week: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger))
    verification_method: Mapped[str] = mapped_column(Text)
    target_count: Mapped[int | None] = mapped_column(SmallInteger)
    # The user's own order on Today. Everything starts at 0: oldest first
    position: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class OccurrenceRow(Base):
    __tablename__ = "quest_occurrences"
    __table_args__ = (
        UniqueConstraint("quest_id", "local_date"),
        CheckConstraint("share_cents >= 0", name="share_not_negative"),
        # Settlement looks for open days only, and almost every old day is closed
        Index(
            "ix_quest_occurrences_open",
            "local_date",
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    quest_id: Mapped[UUID] = mapped_column(ForeignKey("quests.id", ondelete="CASCADE"))
    local_date: Mapped[date]
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    focus_note: Mapped[str | None] = mapped_column(String(120))
    completed_via: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Empty when there is no money on this day
    pledge_id: Mapped[UUID | None] = mapped_column(ForeignKey("pledges.id"), index=True)
    share_cents: Mapped[int | None]
    quest: Mapped[QuestRow] = relationship()


class FreezeDayRow(Base):
    """A day that counts as neither done nor missed."""

    __tablename__ = "freeze_days"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    local_date: Mapped[date] = mapped_column(primary_key=True)


class MakeupRow(Base):
    """A missed task gets one more day. UNIQUE: a miss makes at most one."""

    __tablename__ = "makeups"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'done', 'failed', 'forgiven')",
            name="status_allowed",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    missed_occurrence_id: Mapped[UUID] = mapped_column(
        ForeignKey("quest_occurrences.id", ondelete="CASCADE"), unique=True
    )
    due_date: Mapped[date]
    # The same quest on the next day, if it has one. Empty: a card of its own.
    merged_into_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("quest_occurrences.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    missed: Mapped[OccurrenceRow] = relationship(foreign_keys=[missed_occurrence_id])
