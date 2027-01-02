from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from questbank.db import Base


class ExerciseRow(Base):
    __tablename__ = "exercises"
    __table_args__ = (
        UniqueConstraint("owner_id", "name", postgresql_nulls_not_distinct=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text)
    muscle: Mapped[str] = mapped_column(Text)
    equipment: Mapped[str] = mapped_column(Text)
    rank: Mapped[int] = mapped_column(SmallInteger)  # 1 is a muscle's main lift
    cues: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    youtube_id: Mapped[str | None] = mapped_column(Text)
    # Empty: everybody's. Set: one user's own exercise.
    owner_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )


class WorkoutRow(Base):
    __tablename__ = "workouts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    occurrence_id: Mapped[UUID] = mapped_column(
        ForeignKey("quest_occurrences.id", ondelete="CASCADE"), unique=True
    )
    done_on: Mapped[date]
    muscles: Mapped[list[str]] = mapped_column(ARRAY(Text))
    exercise_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))


class TemplateRow(Base):
    """A workout with a name, like "Push A", to start from another day."""

    __tablename__ = "workout_templates"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    muscles: Mapped[list[str]] = mapped_column(ARRAY(Text))
    exercise_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))


class SetRow(Base):
    __tablename__ = "workout_sets"
    __table_args__ = (
        CheckConstraint("weight_kg >= 0", name="weight_not_negative"),
        CheckConstraint("reps BETWEEN 1 AND 100", name="reps_range"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workout_id: Mapped[UUID] = mapped_column(
        ForeignKey("workouts.id", ondelete="CASCADE"), index=True
    )
    exercise_id: Mapped[UUID] = mapped_column(ForeignKey("exercises.id"), index=True)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(6, 2))  # kg inside, always
    reps: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
