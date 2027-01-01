from collections.abc import Iterable, Sequence
from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from questbank.quests.domain import Quest
from questbank.quests.models import OccurrenceRow, QuestRow
from questbank.quests.task_types import TaskType, VerificationMethod


class QuestRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, quest: Quest) -> QuestRow:
        row = QuestRow(
            id=quest.id,
            user_id=quest.user_id,
            title=quest.title,
            task_type=quest.task_type,
            days_of_week=sorted(quest.days_of_week),
            verification_method=quest.verification_method,
            target_count=quest.target_count,
            created_at=quest.created_at,
        )
        self._session.add(row)
        self._session.flush()
        return row

    def add_occurrences(self, days: Iterable[tuple[UUID, date]]) -> None:
        """Safe to run twice: UNIQUE (quest_id, local_date) absorbs repeats."""
        rows = [{"id": uuid4(), "quest_id": q, "local_date": d} for q, d in days]
        if rows:
            self._session.execute(
                insert(OccurrenceRow).values(rows).on_conflict_do_nothing()
            )

    def active(self, user_id: UUID) -> list[Quest]:
        stmt = select(QuestRow).where(
            QuestRow.user_id == user_id, QuestRow.archived_at.is_(None)
        )
        return [to_domain(row) for row in self._session.scalars(stmt)]

    def due_on(self, user_id: UUID, day: date) -> Sequence[OccurrenceRow]:
        stmt = (
            select(OccurrenceRow)
            .join(QuestRow)
            .where(QuestRow.user_id == user_id, OccurrenceRow.local_date == day)
            .options(selectinload(OccurrenceRow.quest))
            .order_by(QuestRow.created_at, QuestRow.id)
        )
        return self._session.scalars(stmt).all()

    def get_row(self, quest_id: UUID) -> QuestRow | None:
        return self._session.get(QuestRow, quest_id)

    def get_occurrence(self, occurrence_id: UUID) -> OccurrenceRow | None:
        return self._session.get(OccurrenceRow, occurrence_id)

    def list_for(self, user_id: UUID, include_archived: bool) -> Sequence[QuestRow]:
        stmt = select(QuestRow).where(QuestRow.user_id == user_id)
        if not include_archived:
            stmt = stmt.where(QuestRow.archived_at.is_(None))
        stmt = stmt.order_by(QuestRow.created_at.desc(), QuestRow.id.desc())
        return self._session.scalars(stmt).all()

    def remove_pending_from(self, quest_id: UUID, day: date) -> None:
        """Forget future plans. History, and anything already done, stays."""
        self._session.execute(
            delete(OccurrenceRow).where(
                OccurrenceRow.quest_id == quest_id,
                OccurrenceRow.local_date >= day,
                OccurrenceRow.status == "pending",
            )
        )


def to_domain(row: QuestRow) -> Quest:
    return Quest(
        id=row.id,
        user_id=row.user_id,
        title=row.title,
        days_of_week=frozenset(row.days_of_week),
        task_type=TaskType(row.task_type),
        verification_method=VerificationMethod(row.verification_method),
        target_count=row.target_count,
        archived_at=row.archived_at,
        created_at=row.created_at,
    )
