"""Nothing here is stored but your "I set it". The limit follows from the tasks,
so settling twice, a makeup or an appeal can never leave a wrong one behind."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, DateTime, ForeignKey, func, select, true
from sqlalchemy.orm import Mapped, Session, mapped_column

from questbank.db import Base
from questbank.identity.domain import User
from questbank.ledger.models import PledgeRow
from questbank.quests.domain import local_day
from questbank.quests.models import (
    FreezeDayRow,
    MakeupRow,
    OccurrenceRow,
    QuestRow,
)
from questbank.screen_time.rules import DayResult, is_lifted, limit_after

ONE_DAY = timedelta(days=1)
NOTHING_DUE = DayResult(0, 0)


class LimitSetRow(Base):
    """The user says: I've set today's limit on my phone."""

    __tablename__ = "screen_time_confirmations"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    local_date: Mapped[date] = mapped_column(primary_key=True)
    set_confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


@dataclass(frozen=True)
class Policy:
    local_date: date
    limit_minutes: int | None  # None: unlimited
    yesterday_percent: int
    lifted_at: datetime | None
    set_confirmed_at: datetime | None
    applies: bool  # False: practice week, so this is what it would be


class ScreenTimeService:
    def __init__(self, db: Session, now: Callable[[], datetime]) -> None:
        self._db = db
        self._now = now

    def policy(self, user: User) -> Policy | None:
        """None: this user has no screen time at stake today."""
        today = self._today(user)
        practice = user.in_practice_week(today)
        if not practice and not self._at_stake(user, today):
            return None
        days = self._results(user, today - ONE_DAY, today, practice)
        yesterday = days.get(today - ONE_DAY, NOTHING_DUE)
        limit = limit_after(yesterday, user.hardcore_mode)
        lifted_at = None
        if limit is not None:
            makeups = self._makeups(user, today, practice)
            if is_lifted(days.get(today, NOTHING_DUE), makeups.count(None)):
                lifted_at = self._last_done(user, today, makeups)
        if lifted_at or self._is_frozen(user, today):
            limit = None
        said = self._db.get(LimitSetRow, (user.id, today))
        return Policy(
            local_date=today,
            limit_minutes=limit,
            yesterday_percent=yesterday.percent,
            lifted_at=lifted_at,
            set_confirmed_at=said.set_confirmed_at if said else None,
            applies=not practice,
        )

    def confirm(self, user: User) -> None:
        today = self._today(user)
        if self._db.get(LimitSetRow, (user.id, today)) is None:
            self._db.add(
                LimitSetRow(
                    user_id=user.id, local_date=today, set_confirmed_at=self._now()
                )
            )
            self._db.commit()

    def history(self, user: User, days: int = 30) -> list[tuple[date, int | None]]:
        """The limit each day began with, oldest first."""
        today = self._today(user)
        first = today - timedelta(days=days - 1)
        results = self._results(user, first - ONE_DAY, today, practice=False)
        return [
            (day, limit_after(results[day - ONE_DAY], user.hardcore_mode))
            for day in (first + timedelta(days=n) for n in range(days))
            if day - ONE_DAY in results
        ]

    def _results(
        self, user: User, first: date, last: date, practice: bool
    ) -> dict[date, DayResult]:
        counted = OccurrenceRow.status.in_(("completed", "missed", "pending"))
        done = OccurrenceRow.status == "completed"
        stmt = (
            select(
                OccurrenceRow.local_date,
                func.count().filter(counted),
                func.count().filter(done),
            )
            .join(QuestRow)
            .outerjoin(PledgeRow, OccurrenceRow.pledge_id == PledgeRow.id)
            .where(
                QuestRow.user_id == user.id,
                OccurrenceRow.local_date.between(first, last),
                _at_stake(practice),
            )
            .group_by(OccurrenceRow.local_date)
        )
        return {day: DayResult(n, ok) for day, n, ok in self._db.execute(stmt)}

    def _makeups(
        self, user: User, today: date, practice: bool
    ) -> list[datetime | None]:
        """When each makeup of today was done. None: it's still open."""
        mine = (QuestRow.user_id == user.id) & _at_stake(practice)
        stmt = (
            select(MakeupRow.resolved_at)
            .join(MakeupRow.missed)
            .join(QuestRow)
            .outerjoin(PledgeRow, OccurrenceRow.pledge_id == PledgeRow.id)
            .where(mine, MakeupRow.due_date == today)
        )
        # Before 3 a.m. yesterday isn't settled, so its makeups don't exist yet.
        unsettled = (
            select(func.count())
            .select_from(OccurrenceRow)
            .join(QuestRow)
            .outerjoin(PledgeRow, OccurrenceRow.pledge_id == PledgeRow.id)
            .where(
                mine,
                OccurrenceRow.local_date == today - ONE_DAY,
                OccurrenceRow.status == "pending",
            )
        )
        return [*self._db.scalars(stmt), *[None] * (self._db.scalar(unsettled) or 0)]

    def _last_done(
        self, user: User, today: date, makeups: list[datetime | None]
    ) -> datetime:
        """The moment the last thing was finished."""
        latest = self._db.scalar(
            select(func.max(OccurrenceRow.completed_at))
            .join(QuestRow)
            .where(QuestRow.user_id == user.id, OccurrenceRow.local_date == today)
        )
        return max((t for t in (*makeups, latest) if t), default=self._now())

    def _at_stake(self, user: User, today: date) -> bool:
        stmt = select(PledgeRow.id).where(
            PledgeRow.user_id == user.id,
            PledgeRow.screen_time_enabled,
            PledgeRow.status != "unlocked_early",
            PledgeRow.starts_on < today,  # the first day has no yesterday
            PledgeRow.ends_on >= today - ONE_DAY,
        )
        return self._db.scalars(stmt.limit(1)).first() is not None

    def _is_frozen(self, user: User, today: date) -> bool:
        return self._db.get(FreezeDayRow, (user.id, today)) is not None

    def _today(self, user: User) -> date:
        return local_day(self._now(), user.timezone)


def _at_stake(practice: bool) -> ColumnElement[bool]:
    """In the practice week, every task counts. After it, only pledged ones."""
    if practice:
        return true()
    return PledgeRow.screen_time_enabled & (PledgeRow.status != "unlocked_early")
