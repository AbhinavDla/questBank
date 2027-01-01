"""Close every local day that has ended. Safe to run as often as you like."""

import logging
from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Date,
    Exists,
    Interval,
    SQLColumnExpression,
    cast,
    exists,
    func,
    literal,
    select,
)
from sqlalchemy.orm import Session, sessionmaker

from questbank.events import BusFactory
from questbank.identity.models import UserRow
from questbank.identity.repository import lock_user
from questbank.quests.domain import HORIZON_DAYS, OccurrenceStatus
from questbank.quests.events import MakeupFailed, QuestMissed
from questbank.quests.makeups import MakeupStatus
from questbank.quests.models import FreezeDayRow, MakeupRow, OccurrenceRow, QuestRow
from questbank.quests.repository import QuestRepository, to_domain
from questbank.verification.models import VerificationRow

log = logging.getLogger("questbank.settlement")
SETTLE_AFTER = timedelta(hours=3)  # 03:00 local, clear of midnight and clock changes
FURTHEST_AHEAD = timedelta(hours=14)  # no time zone is further ahead of UTC
WAIT_FOR_CHECK = timedelta(days=1)
ONE_DAY = timedelta(days=1)


def open_day(now: datetime) -> ColumnElement[date]:
    """The oldest day still open for each user, worked out in SQL."""
    local_now = func.timezone(UserRow.timezone, literal(now))
    return cast(local_now - cast(SETTLE_AFTER, Interval), Date)


def settle_days(
    sessions: sessionmaker[Session], build_bus: BusFactory, now: datetime
) -> None:
    _plan_ahead(sessions, now)
    with sessions() as db:
        missed = db.execute(
            select(OccurrenceRow.id, QuestRow.user_id)
            .join(QuestRow, OccurrenceRow.quest_id == QuestRow.id)
            .join(UserRow, QuestRow.user_id == UserRow.id)
            .where(
                OccurrenceRow.status == "pending",
                OccurrenceRow.local_date < open_day(now),
                # The same for everyone, so the index can skip the future days
                OccurrenceRow.local_date <= (now + FURTHEST_AHEAD).date(),
                ~_being_checked(OccurrenceRow.id, now),
            )
            .order_by(OccurrenceRow.local_date)
        ).all()
    for occurrence_id, user_id in missed:
        with sessions.begin() as db:  # one small transaction each
            _miss(db, build_bus, occurrence_id, user_id)

    with sessions() as db:  # after the misses, so an old miss can expire too
        expired = db.execute(
            select(MakeupRow.id, QuestRow.user_id)
            .join(MakeupRow.missed)
            .join(QuestRow, OccurrenceRow.quest_id == QuestRow.id)
            .join(UserRow, QuestRow.user_id == UserRow.id)
            .where(
                MakeupRow.status == "pending",
                MakeupRow.due_date < open_day(now),
                ~_being_checked(
                    func.coalesce(MakeupRow.merged_into_id, OccurrenceRow.id), now
                ),
            )
        ).all()
    for makeup_id, user_id in expired:
        with sessions.begin() as db:
            _expire(db, build_bus, makeup_id, user_id, now)

    counts = {"missed": len(missed), "expired": len(expired)}
    log.info("settled days", extra={"fields": counts})


def _being_checked(occurrence_id: SQLColumnExpression[UUID], now: datetime) -> Exists:
    """A photo sent at 23:59 may get its answer after midnight."""
    return exists().where(
        VerificationRow.occurrence_id == occurrence_id,
        VerificationRow.status.in_(("checking", "pending_review")),
        VerificationRow.created_at > now - WAIT_FOR_CHECK,
    )


def _miss(
    db: Session, build_bus: BusFactory, occurrence_id: UUID, user_id: UUID
) -> None:
    lock_user(db, user_id)  # wait for a check-in that is in progress
    occurrence = db.get_one(OccurrenceRow, occurrence_id)
    if occurrence.status != OccurrenceStatus.PENDING:
        return  # done, or settled, since we made the list
    occurrence.status = OccurrenceStatus.MISSED
    due = _day_after(db, user_id, occurrence.local_date)
    db.add(
        MakeupRow(
            missed_occurrence_id=occurrence.id,
            due_date=due,
            merged_into_id=db.scalar(
                select(OccurrenceRow.id).where(
                    OccurrenceRow.quest_id == occurrence.quest_id,
                    OccurrenceRow.local_date == due,
                    OccurrenceRow.status == "pending",
                )
            ),
        )
    )
    db.flush()
    build_bus(db).publish(QuestMissed(user_id, occurrence.id))


def _day_after(db: Session, user_id: UUID, day: date) -> date:
    """The next day that isn't a freeze day: a day off has no makeups."""
    stmt = select(FreezeDayRow.local_date).where(FreezeDayRow.user_id == user_id)
    frozen = set(db.scalars(stmt.where(FreezeDayRow.local_date > day)))
    day += ONE_DAY
    while day in frozen:
        day += ONE_DAY
    return day


def _expire(
    db: Session, build_bus: BusFactory, makeup_id: UUID, user_id: UUID, now: datetime
) -> None:
    lock_user(db, user_id)
    makeup = db.get_one(MakeupRow, makeup_id)
    if makeup.status != MakeupStatus.PENDING:
        return
    makeup.status, makeup.resolved_at = MakeupStatus.FAILED, now
    db.flush()
    build_bus(db).publish(MakeupFailed(user_id, makeup.missed_occurrence_id))


def _plan_ahead(sessions: sessionmaker[Session], now: datetime) -> None:
    """Somebody who never opens the app still has days, and still misses them."""
    planned_until = (
        select(func.max(OccurrenceRow.local_date))
        .where(OccurrenceRow.quest_id == QuestRow.id)
        .scalar_subquery()
    )
    with sessions.begin() as db:
        running_out = db.execute(
            select(QuestRow, open_day(now))
            .join(UserRow, QuestRow.user_id == UserRow.id)
            .where(
                QuestRow.archived_at.is_(None),
                planned_until < open_day(now) + HORIZON_DAYS // 2,
            )
        ).all()
        QuestRepository(db).add_occurrences(
            (quest.id, day)
            for quest, first in running_out
            for day in to_domain(quest).due_days(first)
        )
