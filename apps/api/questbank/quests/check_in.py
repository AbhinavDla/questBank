"""One way to complete a task, whatever the proof is."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.errors import AppError, Conflict
from questbank.events import EventBus
from questbank.identity.domain import User
from questbank.identity.models import UserRow
from questbank.ownership import owned_or_404
from questbank.quests.domain import OccurrenceStatus, local_day
from questbank.quests.models import OccurrenceRow
from questbank.quests.task_types import VerificationMethod
from questbank.verification.domain import (
    Evidence,
    Status,
    VerificationResult,
    VerifierFactory,
)
from questbank.verification.models import TimerRunRow, VerificationRow

DEFAULT_MINUTES = 25


@dataclass(frozen=True)
class QuestCompleted:
    user_id: UUID
    occurrence_id: UUID


class NotToday(Conflict):
    code = "not_today"
    message = "You can only check in on the day itself"


class WrongMethod(Conflict):
    code = "wrong_method"
    message = "This quest is proven in another way"


class CheckRejected(AppError):
    status_code = 422
    code = "verification_rejected"


class CheckInService:
    def __init__(
        self,
        db: Session,
        verifiers: VerifierFactory,
        bus: EventBus,
        now: Callable[[], datetime],
    ) -> None:
        self._db = db
        self._verifiers = verifiers
        self._bus = bus
        self._now = now

    def honor(self, user: User, occurrence_id: UUID, sentence: str) -> OccurrenceRow:
        evidence = Evidence(self._now(), sentence=sentence)
        return self._check_in(user, occurrence_id, VerificationMethod.HONOR, evidence)

    def start_timer(self, user: User, occurrence_id: UUID) -> tuple[datetime, int]:
        occurrence = self._open(user, occurrence_id, VerificationMethod.TIMER)
        run = self._db.merge(
            TimerRunRow(occurrence_id=occurrence.id, started_at=self._now())
        )
        self._db.commit()
        return run.started_at, minutes_for(occurrence)

    def finish_timer(self, user: User, occurrence_id: UUID) -> OccurrenceRow:
        occurrence = self._mine(user, occurrence_id)
        run = self._db.get(TimerRunRow, occurrence.id)
        evidence = Evidence(
            self._now(),
            started_at=run.started_at if run else None,
            minutes=minutes_for(occurrence),
        )
        return self._check_in(user, occurrence_id, VerificationMethod.TIMER, evidence)

    def _check_in(
        self,
        user: User,
        occurrence_id: UUID,
        method: VerificationMethod,
        evidence: Evidence,
    ) -> OccurrenceRow:
        # One lock per user, always taken first: two taps queue up, no deadlocks.
        self._db.execute(
            select(UserRow.id).where(UserRow.id == user.id).with_for_update()
        )
        occurrence = self._mine(user, occurrence_id)
        if occurrence.status == OccurrenceStatus.COMPLETED:
            return occurrence  # a retry: same answer, nothing happens twice
        occurrence = self._open(user, occurrence_id, method)

        result = self._verifiers.for_method(method).verify(evidence)
        self._record(occurrence, method, result, evidence.sentence)
        if result.status is not Status.ACCEPTED:
            self._db.commit()  # keep the record of the attempt
            raise CheckRejected("; ".join(result.reasons))

        occurrence.status = OccurrenceStatus.COMPLETED
        occurrence.completed_at = self._now()
        occurrence.completed_via = method
        self._db.flush()
        # The ledger pays inside this same transaction: done and paid, or neither.
        self._bus.publish(QuestCompleted(user.id, occurrence.id))
        self._db.commit()
        return occurrence

    def _mine(self, user: User, occurrence_id: UUID) -> OccurrenceRow:
        # populate_existing: read the row again now that we hold the lock
        row = self._db.get(OccurrenceRow, occurrence_id, populate_existing=True)
        owned_or_404(row.quest if row else None, user.id)
        assert row is not None
        return row

    def _open(
        self, user: User, occurrence_id: UUID, method: VerificationMethod
    ) -> OccurrenceRow:
        """This task, if it can be checked in now and in this way."""
        occurrence = self._mine(user, occurrence_id)
        if occurrence.quest.verification_method != method:
            raise WrongMethod()
        if (
            occurrence.status != OccurrenceStatus.PENDING
            or occurrence.local_date != local_day(self._now(), user.timezone)
        ):
            raise NotToday()
        return occurrence

    def _record(
        self,
        occurrence: OccurrenceRow,
        method: VerificationMethod,
        result: VerificationResult,
        evidence: str,
    ) -> None:
        self._db.add(
            VerificationRow(
                occurrence_id=occurrence.id,
                method=method,
                status=result.status,
                reasons=list(result.reasons),
                evidence=evidence or None,
            )
        )


def minutes_for(occurrence: OccurrenceRow) -> int:
    return occurrence.quest.target_count or DEFAULT_MINUTES
