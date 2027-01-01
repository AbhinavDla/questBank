"""Quest rules in plain Python: which days a quest is due, in whose midnight."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from questbank.quests.task_types import TaskType, VerificationMethod

HORIZON_DAYS = 14


class OccurrenceStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    MISSED = "missed"
    EXCUSED = "excused"
    FROZEN = "frozen"


@dataclass
class Quest:
    user_id: UUID
    title: str
    days_of_week: frozenset[int]  # 1 is Monday, 7 is Sunday
    task_type: TaskType = TaskType.GENERAL
    verification_method: VerificationMethod = VerificationMethod.HONOR
    target_count: int | None = None
    id: UUID = field(default_factory=uuid4)
    archived_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if not self.days_of_week or not self.days_of_week <= set(range(1, 8)):
            raise ValueError("a quest needs at least one weekday, each 1 to 7")

    def is_due_on(self, day: date) -> bool:
        return self.archived_at is None and day.isoweekday() in self.days_of_week

    def due_days(self, first: date, count: int = HORIZON_DAYS) -> Iterator[date]:
        for offset in range(count):
            day = first + timedelta(days=offset)
            if self.is_due_on(day):
                yield day


def local_day(now: datetime, timezone: str) -> date:
    """The calendar day it is for a user, given one instant in time."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return now.astimezone(ZoneInfo(timezone)).date()


def percent(done: int, total: int) -> int:
    """Rounded down, so 99.5% never claims to be 100%. Nothing due counts as 100."""
    return 100 if total == 0 else done * 100 // total
