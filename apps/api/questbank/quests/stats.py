"""Numbers about the past. Nothing here is stored: a makeup, a freeze day or an
appeal can change the past, and a saved streak would then be wrong."""

from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from itertools import groupby
from typing import Any
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from questbank.cache import Cache
from questbank.helpers.gym.models import SetRow, WorkoutRow
from questbank.identity.domain import User
from questbank.identity.repository import UserRepository
from questbank.quests.domain import local_day, percent
from questbank.quests.models import MakeupRow, OccurrenceRow, QuestRow
from questbank.quests.task_types import TaskType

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
    db: Session,
    user_id: UUID,
    first: date,
    last: date,
    quest_id: UUID | None = None,
    pledge_id: UUID | None = None,
) -> list[Day]:
    """Every task from first to last, oldest first. A miss that was made up is
    "recovered", and one that can still be made up is "pending"."""
    status = case(
        (MakeupRow.status == "done", "recovered"),
        (MakeupRow.status == "forgiven", "excused"),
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
    if pledge_id is not None:
        stmt = stmt.where(OccurrenceRow.pledge_id == pledge_id)
    return [Day(*row) for row in db.execute(stmt)]


def days_without_log(db: Session, quest_id: UUID, today: date) -> int:
    """Past gym days that were proven with a photo, but with no set written down."""
    logged = select(WorkoutRow.occurrence_id).where(
        WorkoutRow.id.in_(select(SetRow.workout_id))
    )
    stmt = (
        select(func.count())
        .select_from(OccurrenceRow)
        .join(OccurrenceRow.quest)
        .where(
            QuestRow.id == quest_id,
            QuestRow.task_type == TaskType.GYM,
            OccurrenceRow.status == "completed",
            OccurrenceRow.local_date < today,
            OccurrenceRow.id.not_in(logged),
        )
    )
    return db.scalar(stmt) or 0


def day_by_day(days: Iterable[Day]) -> list[tuple[date, str]]:
    return [
        (day, whole_day(d.status for d in tasks))
        for day, tasks in groupby(days, key=lambda d: d.day)
    ]


def stats_key(user: User, today: date) -> str:
    """A new day or another first weekday is another question, so another key."""
    return f"stats:{user.id}:{today}:{user.week_start}"


def my_numbers(db: Session, user: User, today: date) -> dict[str, Any]:
    """Reads the user's whole past. Plain data, so that it can be cached."""
    days = history(db, user.id, date.min, today)
    month = [d for d in days if d.day > today - timedelta(days=30)]
    week = [d for d in days if d.day >= week_start(today, user.week_start)]
    streaks = Stats.of([status for _, status in day_by_day(days)])
    return {
        "today_percent": completion(d.status for d in days if d.day == today),
        "week_percent": completion(d.status for d in week),
        "month": {**asdict(streaks), "percent": completion(d.status for d in month)},
    }


def forget_stats(db: Session, cache: Cache, user_id: UUID, now: datetime) -> None:
    """A job, so it runs after the change is committed. Earlier, somebody could
    read the old rows and put them straight back into the cache."""
    user = UserRepository(db).get(user_id)
    if user is not None:
        cache.delete(stats_key(user, local_day(now, user.timezone)))
