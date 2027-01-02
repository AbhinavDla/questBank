"""Which reminder is due for whom, and what does it say?"""

from collections.abc import Sequence
from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import Date, Row, Time, cast, exists, func, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from questbank.identity.domain import User
from questbank.identity.models import UserRow
from questbank.identity.repository import UserRepository
from questbank.jobs.queue import enqueue
from questbank.quests.models import MakeupRow, OccurrenceRow, QuestRow
from questbank.reminders.models import PushDeviceRow, ReminderRow
from questbank.reminders.push import DeviceGone, Push
from questbank.screen_time.service import ScreenTimeService

MORNING, EVENING = "morning", "evening"
MORNING_FROM, MORNING_UNTIL = time(8), time(12)


def remind(sessions: sessionmaker[Session], now: datetime) -> None:
    """Runs every 15 minutes, and finds whoever's own clock says it's time."""
    with sessions() as db:
        due = [
            (user_id, day, kind)
            for kind in (MORNING, EVENING)
            for user_id, day in _due(db, kind, now)
        ]
    for user_id, day, kind in due:
        with sessions.begin() as db:  # the mark and the messages: both, or neither
            if not _first(db, user_id, day, kind):
                continue
            user = UserRepository(db).get(user_id)
            assert user is not None
            body = (
                evening_text(*_open(db, user_id, day))
                if kind == EVENING
                else _morning_text(db, user, now)
            )
            if body:
                notify(db, user_id, body)


def notify(db: Session, user_id: UUID, body: str) -> int:
    """One job per device, so a phone that fails doesn't repeat it on the laptop."""
    devices = db.scalars(
        select(PushDeviceRow.id).where(PushDeviceRow.user_id == user_id)
    ).all()
    for device_id in devices:
        enqueue(db, "push", {"device_id": str(device_id), "body": body})
    return len(devices)


def send_push(db: Session, push: Push, device_id: UUID, body: str) -> None:
    device = db.get(PushDeviceRow, device_id)
    if device is None:
        return
    message = {"title": "QuestBank", "body": body, "url": "/today"}
    try:
        push.send(device.endpoint, device.p256dh, device.auth, message)
    except DeviceGone:
        db.delete(device)


def evening_text(quests: int, makeups: int) -> str | None:
    """Only how many. Titles are private, and a lock screen isn't."""
    parts = [
        f"{count} {word}{'' if count == 1 else 's'}"
        for count, word in ((quests, "quest"), (makeups, "makeup"))
        if count
    ]
    return f"{' and '.join(parts)} left today." if parts else None


def _morning_text(db: Session, user: User, now: datetime) -> str | None:
    policy = ScreenTimeService(db, lambda: now).policy(user)
    if policy is None or not policy.applies or policy.limit_minutes is None:
        return None
    return f"Entertainment limit today: {policy.limit_minutes} min."


def _due(db: Session, kind: str, now: datetime) -> Sequence[Row[UUID, date]]:
    """Each user and their day, worked out in SQL: everyone has their own clock."""
    local = func.timezone(UserRow.timezone, literal(now))
    day, clock = cast(local, Date), cast(local, Time)
    is_time = (
        clock >= UserRow.remind_at
        if kind == EVENING
        else clock.between(MORNING_FROM, MORNING_UNTIL)
    )
    return db.execute(
        select(UserRow.id, day).where(
            is_time,
            exists().where(PushDeviceRow.user_id == UserRow.id),
            ~exists().where(
                ReminderRow.user_id == UserRow.id,
                ReminderRow.local_date == day,
                ReminderRow.kind == kind,
            ),
        )
    ).all()


def _first(db: Session, user_id: UUID, day: date, kind: str) -> bool:
    """False when another worker was faster."""
    stmt = (
        insert(ReminderRow)
        .values(user_id=user_id, local_date=day, kind=kind)
        .on_conflict_do_nothing()
        .returning(ReminderRow.user_id)
    )
    return db.scalar(stmt) is not None


def _open(db: Session, user_id: UUID, day: date) -> tuple[int, int]:
    quests = (
        select(func.count())
        .select_from(OccurrenceRow)
        .join(QuestRow)
        .where(
            QuestRow.user_id == user_id,
            OccurrenceRow.local_date == day,
            OccurrenceRow.status == "pending",
        )
    )
    makeups = (
        select(func.count())
        .select_from(MakeupRow)
        .join(MakeupRow.missed)
        .join(QuestRow)
        .where(
            QuestRow.user_id == user_id,
            MakeupRow.due_date == day,
            MakeupRow.status == "pending",
        )
    )
    return db.scalar(quests) or 0, db.scalar(makeups) or 0
