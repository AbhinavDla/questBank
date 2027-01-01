"""Freeze days: a day off that you announce the night before."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from questbank.errors import Conflict
from questbank.identity.domain import User
from questbank.identity.repository import lock_user
from questbank.ledger.money import Money
from questbank.ledger.policy import respread
from questbank.quests.domain import OccurrenceStatus, local_day
from questbank.quests.models import FreezeDayRow, OccurrenceRow, QuestRow

PER_MONTH = 2


class TooLateToFreeze(Conflict):
    code = "too_late_to_freeze"
    message = "Freeze days must be set by the night before"


class NoFreezesLeft(Conflict):
    code = "no_freezes_left"


class LastPledgeDay(Conflict):
    code = "last_pledge_day"
    message = "No later day could carry this day's money, so it can't be frozen"


@dataclass(frozen=True)
class Freezes:
    upcoming: Sequence[date]
    left_this_month: int


class FreezeService:
    def __init__(self, db: Session, now: Callable[[], datetime]) -> None:
        self._db = db
        self._now = now

    def overview(self, user: User) -> Freezes:
        today = local_day(self._now(), user.timezone)
        upcoming = self._db.scalars(
            select(FreezeDayRow.local_date)
            .where(FreezeDayRow.user_id == user.id, FreezeDayRow.local_date >= today)
            .order_by(FreezeDayRow.local_date)
        ).all()
        return Freezes(upcoming, PER_MONTH - self._used(user, today))

    def freeze(self, user: User, day: date) -> Freezes:
        lock_user(self._db, user.id)  # two requests queue up here, so nobody gets three
        if day <= local_day(self._now(), user.timezone):
            raise TooLateToFreeze()
        if self._db.get(FreezeDayRow, (user.id, day)):
            return self.overview(user)  # a retry
        if self._used(user, day) >= PER_MONTH:
            raise NoFreezesLeft(f"No freeze days left in {day:%B}")
        self._db.add(FreezeDayRow(user_id=user.id, local_date=day))
        self._freeze_tasks(user, day)
        self._db.commit()
        return self.overview(user)

    def _used(self, user: User, day: date) -> int:
        """Counted in the month of the frozen day, whenever it was asked for."""
        month = func.date_trunc("month", FreezeDayRow.local_date)
        stmt = select(func.count()).where(
            FreezeDayRow.user_id == user.id, month == func.date_trunc("month", day)
        )
        return self._db.scalar(stmt) or 0

    def _freeze_tasks(self, user: User, day: date) -> None:
        """No ledger entry: the money stays locked, on other days."""
        frozen = self._db.scalars(
            select(OccurrenceRow)
            .join(QuestRow)
            .where(
                QuestRow.user_id == user.id,
                OccurrenceRow.local_date == day,
                OccurrenceRow.status == OccurrenceStatus.PENDING,
            )
        ).all()
        for row in frozen:
            row.status = OccurrenceStatus.FROZEN
        self._db.flush()

        share = Money(sum(row.share_cents or 0 for row in frozen))
        if not share.cents:
            return
        waiting = self._db.scalars(
            select(OccurrenceRow)
            .where(
                OccurrenceRow.pledge_id == frozen[0].pledge_id,
                OccurrenceRow.status == OccurrenceStatus.PENDING,
                OccurrenceRow.local_date >= local_day(self._now(), user.timezone),
            )
            .order_by(OccurrenceRow.local_date, OccurrenceRow.id)
        ).all()
        if not waiting:
            self._db.rollback()
            raise LastPledgeDay()
        shares = respread(share, [Money(row.share_cents or 0) for row in waiting])
        for row, new in zip(waiting, shares, strict=True):
            row.share_cents = new.cents
        for row in frozen:
            row.share_cents = None
