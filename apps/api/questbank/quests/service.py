from collections.abc import Callable
from datetime import date, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from questbank.errors import Conflict
from questbank.identity.domain import User
from questbank.ownership import owned_or_404
from questbank.quests.domain import Quest, local_day
from questbank.quests.models import MakeupRow, OccurrenceRow, QuestRow
from questbank.quests.repository import QuestRepository, to_domain
from questbank.quests.task_types import (
    TaskType,
    VerificationMethod,
    detect_task_type,
)


class OccurrenceSettled(Conflict):
    code = "occurrence_settled"
    message = "That day is over, so it can't be changed"


class QuestInLockedPledge(Conflict):
    code = "quest_in_locked_pledge"
    message = "This quest is in an active pledge. Change it after the pledge ends"


class QuestService:
    def __init__(
        self, db: Session, quests: QuestRepository, now: Callable[[], datetime]
    ) -> None:
        self._db = db
        self._quests = quests
        self._now = now

    def create(
        self,
        user: User,
        title: str,
        days_of_week: frozenset[int],
        task_type: TaskType | None = None,
        verification_method: VerificationMethod | None = None,
        target_count: int | None = None,
    ) -> QuestRow:
        guess = detect_task_type(title)  # whatever the user didn't choose
        quest = Quest(
            user_id=user.id,
            title=title,
            days_of_week=days_of_week,
            task_type=task_type or guess.task_type,
            verification_method=verification_method or guess.verification_method,
            target_count=target_count or guess.target_count,
        )
        row = self._quests.add(quest)
        self._plan(quest, self._today(user))
        self._db.commit()  # the quest and its days appear together, or not at all
        return row

    def today(
        self, user: User
    ) -> tuple[date, list[tuple[OccurrenceRow, MakeupRow | None]]]:
        """Today's tasks, each with the makeup it carries, then the other makeups."""
        day = self._today(user)
        # Keep two weeks planned ahead, however long the user was away.
        self._quests.add_occurrences(
            (quest.id, due)
            for quest in self._quests.active(user.id)
            for due in quest.due_days(day)
        )
        self._db.commit()
        rows = self._quests.due_on(user.id, day)
        makeups = self._quests.makeups_due(user.id, day)
        merged = {m.merged_into_id: m for m in makeups}
        own = [m for m in makeups if m.merged_into_id is None]
        return day, [(row, merged.get(row.id)) for row in rows] + [
            (makeup.missed, makeup) for makeup in own
        ]

    def get(self, user: User, quest_id: UUID) -> QuestRow:
        return owned_or_404(self._quests.get_row(quest_id), user.id)

    def edit(self, user: User, quest_id: UUID, changes: dict[str, object]) -> QuestRow:
        row = self.get(user, quest_id)
        if _weakens(row, changes) and self._quests.has_money_on_it(row.id):
            raise QuestInLockedPledge()
        for name, value in changes.items():
            setattr(row, name, sorted(value) if isinstance(value, frozenset) else value)
        if "days_of_week" in changes:
            today = self._today(user)
            self._quests.remove_pending_from(row.id, today)
            self._plan(to_domain(row), today)
        self._db.commit()
        return row

    def reorder(self, user: User, quest_ids: list[UUID]) -> None:
        self._quests.set_order(user.id, quest_ids)
        self._db.commit()

    def archive(self, user: User, quest_id: UUID) -> QuestRow:
        row = self.get(user, quest_id)
        if self._quests.has_money_on_it(row.id):
            raise QuestInLockedPledge()
        row.archived_at = row.archived_at or self._now()  # twice changes nothing
        self._quests.remove_pending_from(row.id, self._today(user))
        self._db.commit()
        return row

    def occurrence(self, user: User, occurrence_id: UUID) -> OccurrenceRow:
        row = self._quests.get_occurrence(occurrence_id)
        owned_or_404(row.quest if row else None, user.id)
        assert row is not None
        return row

    def with_makeup(self, row: OccurrenceRow) -> tuple[OccurrenceRow, MakeupRow | None]:
        """The makeup to show with one task: its own, or the one it carries."""
        own = self._quests.makeup_of(row.id)
        if own is not None and own.merged_into_id is None:
            return row, own
        return row, self._quests.makeup_merged_into(row.id)

    def set_note(
        self, user: User, occurrence_id: UUID, note: str | None
    ) -> OccurrenceRow:
        row = self.occurrence(user, occurrence_id)
        if row.local_date < self._today(user):
            raise OccurrenceSettled()
        row.focus_note = note
        self._db.commit()
        return row

    def _today(self, user: User) -> date:
        return local_day(self._now(), user.timezone)

    def _plan(self, quest: Quest, first: date) -> None:
        self._quests.add_occurrences((quest.id, day) for day in quest.due_days(first))


def _weakens(row: QuestRow, changes: dict[str, object]) -> bool:
    """Would this make a pledged task easier, or easier to fake?"""
    if {"days_of_week", "task_type", "verification_method"} & changes.keys():
        return True
    target = changes.get("target_count")  # raising it is fine
    return isinstance(target, int) and target < (row.target_count or 0)
