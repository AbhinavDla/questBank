from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from questbank.quests.check_in import Timing
from questbank.quests.domain import percent
from questbank.quests.models import MakeupRow, OccurrenceRow
from questbank.quests.task_types import MAX_TARGET, TaskType, VerificationMethod

Weekday = Annotated[int, Field(ge=1, le=7)]
Days = Annotated[frozenset[Weekday], Field(min_length=1)]
Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]
Target = Annotated[int, Field(ge=1, le=MAX_TARGET)]


class QuestIn(BaseModel):
    title: Title
    days_of_week: Days
    # Left out: guessed from the title
    task_type: TaskType | None = None
    verification_method: VerificationMethod | None = None
    target_count: Target | None = None


class QuestPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    days_of_week: Days | None = None
    task_type: TaskType | None = None
    verification_method: VerificationMethod | None = None
    target_count: Target | None = None


class OrderIn(BaseModel):
    quest_ids: list[UUID] = Field(max_length=100)


class QuestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    task_type: str
    verification_method: str
    target_count: int | None
    days_of_week: list[int]
    archived_at: datetime | None


class StatsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    percent: int | None  # None: nothing decided yet
    current_streak: int
    best_streak: int


class QuestDetailOut(QuestOut):
    stats: StatsOut
    days_without_log: int  # a gym quest that was done, with no set written down


class MyStatsOut(BaseModel):
    today_percent: int | None
    week_percent: int | None
    month: StatsOut  # the last 30 days; the best streak is of all time
    earned_back: int
    forfeited: int


class CalendarOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    quest_id: UUID
    title: str
    day: date
    status: str


class GuessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_type: TaskType
    verification_method: VerificationMethod
    target_count: int | None


class NoteIn(BaseModel):
    focus_note: str | None = Field(max_length=120)


class HonorIn(BaseModel):
    sentence: str = Field(max_length=500)


class TimerOut(BaseModel):
    counted_seconds: int
    minutes: int
    minutes_with_makeup: int
    photo_in_seconds: int | None  # None: no photo asked for now

    @classmethod
    def build(cls, timing: Timing, now: datetime) -> "TimerOut":
        due = timing.photo_due_at
        return cls(
            counted_seconds=timing.counted_seconds,
            minutes=timing.minutes,
            minutes_with_makeup=timing.minutes_with_makeup,
            photo_in_seconds=max(0, int((due - now).total_seconds())) if due else None,
        )


class MakeupOut(BaseModel):
    missed_on: date
    status: str
    own_card: bool  # False: it's part of today's task


class OccurrenceOut(BaseModel):
    id: UUID
    quest_id: UUID
    local_date: date
    title: str
    task_type: str
    verification_method: str
    target_count: int | None
    status: str
    completed_via: str | None
    completed_at: datetime | None
    share_cents: int | None
    focus_note: str | None
    makeup: MakeupOut | None

    @classmethod
    def build(
        cls, row: OccurrenceRow, makeup: MakeupRow | None = None
    ) -> "OccurrenceOut":
        return cls(
            id=row.id,
            quest_id=row.quest_id,
            local_date=row.local_date,
            title=row.quest.title,
            task_type=row.quest.task_type,
            verification_method=row.quest.verification_method,
            target_count=row.quest.target_count,
            status=_status(row, makeup),
            completed_via=row.completed_via,
            completed_at=row.completed_at,
            share_cents=row.share_cents,
            focus_note=row.focus_note,
            makeup=MakeupOut(
                missed_on=makeup.missed.local_date,
                status=makeup.status,
                own_card=makeup.missed_occurrence_id == row.id,
            )
            if makeup
            else None,
        )


def _status(row: OccurrenceRow, makeup: MakeupRow | None) -> str:
    """A makeup on its own card is open or done, like any other task."""
    if makeup is None or makeup.missed_occurrence_id != row.id:
        return row.status
    return {"pending": "pending", "done": "completed"}.get(makeup.status, row.status)


class ProgressOut(BaseModel):
    done: int
    total: int
    percent: int

    @classmethod
    def build(cls, statuses: list[str]) -> "ProgressOut":
        done = statuses.count("completed")
        total = done + statuses.count("pending") + statuses.count("missed")
        return cls(done=done, total=total, percent=percent(done, total))


class TodayOut(BaseModel):
    local_date: date
    progress: ProgressOut
    occurrences: list[OccurrenceOut]
