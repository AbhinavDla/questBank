"""Numbers about the past. Nothing here is stored: a makeup, a freeze day or an
appeal can change the past, and a saved streak would then be wrong."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import groupby
from uuid import UUID

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from questbank.quests.domain import percent
from questbank.quests.models import MakeupRow, OccurrenceRow, QuestRow

COUNTS = {"completed", "recovered"}
SKIPPED = {"pending", "frozen", "excused"}


def streak(newest_first: Iterable[str]) -> int:
    length = 0
    for status in newest_first:
        if status in SKIPPED:
            continue
        if status not in COUNTS:
            break
        length += 1
    return length


def best_streak(statuses: Iterable[str]) -> int:
    best = current = 0
    for status in statuses:
        if status in COUNTS:
            current += 1
        elif status not in SKIPPED:
            current = 0
        best = max(best, current)
    return best


def completion(statuses: Iterable[str]) -> int | None:
    """Percent of the decided days that were done. None: nothing decided yet."""
    decided = [s for s in statuses if s not in SKIPPED]
    if not decided:
        return None
    return percent(sum(s in COUNTS for s in decided), len(decided))


def week_start(day: date, first_weekday: int) -> date:
    """first_weekday: 1 is Monday, 7 is Sunday."""
    return day - timedelta(days=(day.isoweekday() - first_weekday) % 7)


def whole_day(statuses: Iterable[str]) -> str:
    """Many tasks, one answer: a day counts only if nothing was missed."""
    found = set(statuses)
    for status in ("missed", "pending", "completed", "recovered"):
        if status in found:
            return status
    return "excused"


@dataclass(frozen=True)
class Day:
    quest_id: UUID
    title: str
    day: date
    status: str


@dataclass(frozen=True)
class Stats:
    percent: int | None
    current_streak: int
    best_streak: int

    @classmethod
    def of(cls, oldest_first: Sequence[str]) -> "Stats":
        return cls(
            percent=completion(oldest_first),
            current_streak=streak(reversed(oldest_first)),
            best_streak=best_streak(oldest_first),
        )


def history(
    db: Session, user_id: UUID, first: date, last: date, quest_id: UUID | None = None
) -> list[Day]:
    """Every task from first to last, oldest first. A miss that was made up is
    "recovered", and one that can still be made up is "pending"."""
    status = case(
        (MakeupRow.status == "done", "recovered"),
        (MakeupRow.status == "pending", "pending"),
        else_=OccurrenceRow.status,
    )
    stmt = (
        select(QuestRow.id, QuestRow.title, OccurrenceRow.local_date, status)
        .select_from(OccurrenceRow)
        .join(OccurrenceRow.quest)
        .outerjoin(MakeupRow, MakeupRow.missed_occurrence_id == OccurrenceRow.id)
        .where(
            QuestRow.user_id == user_id, OccurrenceRow.local_date.between(first, last)
        )
        .order_by(OccurrenceRow.local_date, QuestRow.created_at, QuestRow.id)
    )
    if quest_id is not None:
        stmt = stmt.where(QuestRow.id == quest_id)
    return [Day(*row) for row in db.execute(stmt)]


def day_by_day(days: Iterable[Day]) -> list[tuple[date, str]]:
    return [
        (day, whole_day(d.status for d in tasks))
        for day, tasks in groupby(days, key=lambda d: d.day)
    ]
