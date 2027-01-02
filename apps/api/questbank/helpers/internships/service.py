"""Log applications. Enough of them complete the task, without a check-in."""

from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from questbank.errors import Conflict
from questbank.helpers.internships.models import ApplicationRow
from questbank.helpers.internships.rules import SOURCES, target_reached
from questbank.helpers.internships.schemas import (
    ApplicationIn,
    ApplicationOut,
    InternshipsView,
    SourceOut,
)
from questbank.identity.domain import User
from questbank.ownership import owned_or_404
from questbank.quests.check_in import CheckInService, NotToday
from questbank.quests.domain import OccurrenceStatus, local_day
from questbank.quests.makeups import units_needed
from questbank.quests.models import OccurrenceRow
from questbank.quests.repository import QuestRepository
from questbank.quests.task_types import VerificationMethod

LOG = VerificationMethod.APPLICATION_LOG


class DuplicateApplication(Conflict):
    code = "duplicate_application"
    message = "You already logged this one"


class InternshipHelper:
    def __init__(
        self, db: Session, check_in: CheckInService, now: Callable[[], datetime]
    ) -> None:
        self._db = db
        self._check_in = check_in
        self._now = now

    def view(self, user: User, occurrence: OccurrenceRow) -> InternshipsView:
        logged = self._logged(occurrence)
        return InternshipsView(
            target=units_needed(LOG, occurrence.quest.target_count),
            count=len(logged),
            done=occurrence.status == OccurrenceStatus.COMPLETED,
            applications=[ApplicationOut.model_validate(row) for row in logged],
            sources=[SourceOut.model_validate(source) for source in SOURCES],
        )

    def add(
        self, user: User, occurrence: OccurrenceRow, entry: ApplicationIn
    ) -> InternshipsView:
        today = local_day(self._now(), user.timezone)
        makeup = QuestRepository(self._db).makeup_of(occurrence.id)
        if today not in (occurrence.local_date, makeup.due_date if makeup else None):
            raise NotToday()
        self._db.add(
            ApplicationRow(
                user_id=user.id,
                occurrence_id=occurrence.id,
                applied_on=today,
                **entry.model_dump(),
            )
        )
        try:
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            raise DuplicateApplication() from None

        done = occurrence.status == OccurrenceStatus.COMPLETED
        target = units_needed(LOG, occurrence.quest.target_count)
        total = len(self._logged(occurrence))
        counts = occurrence.quest.verification_method == LOG
        if counts and target_reached(total, target, done):
            # The same door as every other check-in, with its lock and its events
            self._check_in.count(user, occurrence.id, LOG, total)
        return self.view(user, occurrence)

    def remove(self, user: User, application_id: UUID) -> None:
        self._mine(user, application_id).deleted_at = self._now()
        self._db.commit()

    def change(
        self, user: User, application_id: UUID, changes: dict[str, Any]
    ) -> ApplicationRow:
        row = self._mine(user, application_id)
        for name, value in changes.items():
            setattr(row, name, value)
        self._db.commit()
        return row

    def everything(self, user: User) -> Sequence[ApplicationRow]:
        """The last 500, newest first."""
        return self._db.scalars(
            select(ApplicationRow)
            .where(
                ApplicationRow.user_id == user.id, ApplicationRow.deleted_at.is_(None)
            )
            .order_by(ApplicationRow.created_at.desc())
            .limit(500)
        ).all()

    def _mine(self, user: User, application_id: UUID) -> ApplicationRow:
        row = self._db.get(ApplicationRow, application_id)
        return owned_or_404(row if row and not row.deleted_at else None, user.id)

    def _logged(self, occurrence: OccurrenceRow) -> Sequence[ApplicationRow]:
        return self._db.scalars(
            select(ApplicationRow)
            .where(
                ApplicationRow.occurrence_id == occurrence.id,
                ApplicationRow.deleted_at.is_(None),
            )
            .order_by(ApplicationRow.created_at.desc())
        ).all()
