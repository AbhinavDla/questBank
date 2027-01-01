"""Two ways to prove a LeetCode task: you tap Verify, or the worker looks."""

from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, and_, delete, select
from sqlalchemy.orm import Session, sessionmaker

from questbank.errors import Conflict
from questbank.events import BusFactory
from questbank.identity.domain import User
from questbank.identity.models import UserRow
from questbank.identity.repository import UserRepository
from questbank.quests.check_in import CheckInService
from questbank.quests.domain import local_day
from questbank.quests.makeups import units_needed
from questbank.quests.models import OccurrenceRow, QuestRow
from questbank.quests.task_types import VerificationMethod
from questbank.verification.domain import Status, verifiers
from questbank.verification.leetcode import (
    LeetCodeClient,
    LeetCodeUnavailable,
    Solved,
    solved_on,
)
from questbank.verification.models import VerificationRow

LEETCODE = VerificationMethod.LEETCODE
LOOK_BACK = timedelta(days=3)  # older days have been settled, in every time zone


class NoUsername(Conflict):
    code = "no_leetcode_username"
    message = "Add your LeetCode username to your profile first"


def verify_now(
    user: User,
    occurrence_id: UUID,
    client: LeetCodeClient,
    check_in: CheckInService,
    now: Callable[[], datetime],
) -> OccurrenceRow:
    if not user.leetcode_username:
        raise NoUsername()
    check_in.ensure_open(user, occurrence_id, LEETCODE)  # cheap, so first
    solved = client.recent_solved(user.leetcode_username)  # slow, so before the lock
    today = solved_on(solved, local_day(now(), user.timezone), user.timezone)
    return check_in.count(user, occurrence_id, LEETCODE, len(today))


def check_open_tasks(
    sessions: sessionmaker[Session],
    client: LeetCodeClient,
    build_bus: BusFactory,
    now: datetime,
) -> None:
    """For everyone with an open LeetCode task, without a tap."""
    with sessions() as db:
        tasks = db.execute(
            select(OccurrenceRow.id, OccurrenceRow.local_date, QuestRow.user_id)
            .join(QuestRow, OccurrenceRow.quest_id == QuestRow.id)
            .join(UserRow, QuestRow.user_id == UserRow.id)
            .where(
                QuestRow.verification_method == LEETCODE,
                OccurrenceRow.status == "pending",
                OccurrenceRow.local_date.between(
                    (now - LOOK_BACK).date(), (now + timedelta(days=1)).date()
                ),
                UserRow.leetcode_username != "",
            )
        ).all()
    answers: dict[str, list[Solved]] = {}
    down = False
    for occurrence_id, day, user_id in tasks:
        with sessions() as db:
            user = UserRepository(db).get(user_id)
        if user is None or day > local_day(now, user.timezone):
            continue
        name = user.leetcode_username
        if name not in answers and not down:
            try:
                answers[name] = client.recent_solved(name)
            except LeetCodeUnavailable:
                down = True  # don't knock again for every user
        if name in answers:
            solved = solved_on(answers[name], day, user.timezone)
            _finish(sessions, build_bus, user, occurrence_id, solved)
        else:
            _hold(sessions, occurrence_id)


def _finish(
    sessions: sessionmaker[Session],
    build_bus: BusFactory,
    user: User,
    occurrence_id: UUID,
    solved: list[Solved],
) -> None:
    with sessions() as db:
        db.execute(delete(VerificationRow).where(_held(occurrence_id)))
        quest = db.get_one(OccurrenceRow, occurrence_id).quest
        if len(solved) >= max(1, units_needed(LEETCODE, quest.target_count)):
            # It counts for the moment it was solved, even if we ask a day later.
            at = solved[-1].solved_at
            check_in = CheckInService(db, verifiers, build_bus(db), lambda: at)
            check_in.count(user, occurrence_id, LEETCODE, len(solved))
        db.commit()


def _hold(sessions: sessionmaker[Session], occurrence_id: UUID) -> None:
    """Settlement leaves a task alone while a check is open."""
    with sessions.begin() as db:
        if db.scalar(select(VerificationRow.id).where(_held(occurrence_id))):
            return
        db.add(
            VerificationRow(
                occurrence_id=occurrence_id,
                method=LEETCODE,
                status=Status.PENDING_REVIEW,
                reasons=[LeetCodeUnavailable.message],
            )
        )


def _held(occurrence_id: UUID) -> ColumnElement[bool]:
    return and_(
        VerificationRow.occurrence_id == occurrence_id,
        VerificationRow.method == LEETCODE,
        VerificationRow.status == Status.PENDING_REVIEW,
    )
