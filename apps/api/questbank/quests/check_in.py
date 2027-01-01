"""One way to complete a task, whatever the proof is."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from questbank.errors import AppError, Conflict
from questbank.events import EventBus
from questbank.identity.domain import User
from questbank.identity.repository import lock_user
from questbank.ownership import owned_or_404
from questbank.quests.domain import OccurrenceStatus, local_day
from questbank.quests.events import MakeupCompleted, QuestCompleted, TaskEvent
from questbank.quests.makeups import MakeupStatus, covered, units_needed
from questbank.quests.models import MakeupRow, OccurrenceRow
from questbank.quests.repository import QuestRepository
from questbank.quests.task_types import VerificationMethod
from questbank.verification.domain import (
    Evidence,
    Status,
    VerificationResult,
    VerifierFactory,
)
from questbank.verification.models import TimerRunRow, VerificationRow


class NotToday(Conflict):
    code = "not_today"
    message = "You can only check in on the day itself"


class WrongMethod(Conflict):
    code = "wrong_method"
    message = "This quest is proven in another way"


class AlreadyCompleted(Conflict):
    code = "already_completed"
    message = "Already checked in"


class CheckRejected(AppError):
    status_code = 422
    code = "verification_rejected"


@dataclass(frozen=True)
class Step:
    """One thing a check-in can complete: today's task, or a makeup."""

    row: OccurrenceRow | MakeupRow
    needs: int  # minutes or a count, 0 for "just do it"


class CheckInService:
    def __init__(
        self,
        db: Session,
        verifiers: VerifierFactory,
        bus: EventBus,
        now: Callable[[], datetime],
    ) -> None:
        self._db = db
        self._quests = QuestRepository(db)
        self._verifiers = verifiers
        self._bus = bus
        self._now = now

    def honor(self, user: User, occurrence_id: UUID, sentence: str) -> OccurrenceRow:
        return self._check_in(
            user,
            occurrence_id,
            VerificationMethod.HONOR,
            lambda _: Evidence(self._now(), sentence=sentence),
        )

    def start_timer(self, user: User, occurrence_id: UUID) -> tuple[datetime, int, int]:
        """When it began, the minutes for the first task, and for all of them."""
        occurrence = self._mine(user, occurrence_id)
        steps = self._open_steps(user, occurrence, VerificationMethod.TIMER)
        if not steps:
            raise NotToday()
        run = self._db.merge(
            TimerRunRow(occurrence_id=occurrence.id, started_at=self._now())
        )
        self._db.commit()
        return run.started_at, steps[0].needs, sum(step.needs for step in steps)

    def finish_timer(self, user: User, occurrence_id: UUID) -> OccurrenceRow:
        def evidence(minutes: int) -> Evidence:
            run = self._db.get(TimerRunRow, occurrence_id)
            started_at = run.started_at if run else None
            return Evidence(self._now(), started_at=started_at, needed=minutes)

        done = self._check_in(user, occurrence_id, VerificationMethod.TIMER, evidence)
        if run := self._db.get(TimerRunRow, occurrence_id):
            self._db.delete(run)  # the same minutes never count twice
            self._db.commit()
        return done

    def count(
        self, user: User, occurrence_id: UUID, method: VerificationMethod, total: int
    ) -> OccurrenceRow:
        """For a proof that is a number, like problems solved today."""

        def evidence(needed: int) -> Evidence:
            # Today's task may have used some already. The makeup needs its own.
            occurrence = self._mine(user, occurrence_id)
            done = occurrence.status == OccurrenceStatus.COMPLETED
            left = max(0, total - needed) if done else total
            return Evidence(self._now(), count=left, needed=needed)

        return self._check_in(user, occurrence_id, method, evidence)

    def ensure_open(
        self, user: User, occurrence_id: UUID, method: VerificationMethod
    ) -> OccurrenceRow:
        """Stop early when a proof couldn't count anyway."""
        occurrence = self._mine(user, occurrence_id)
        if not self._open_steps(user, occurrence, method):
            raise AlreadyCompleted()
        return occurrence

    def complete(
        self, user: User, occurrence_id: UUID, method: VerificationMethod
    ) -> None:
        """For a proof that was judged elsewhere. The caller commits."""
        lock_user(self._db, user.id)
        occurrence = self._mine(user, occurrence_id)
        steps = self._open_steps(user, occurrence, method)
        self._complete(user.id, steps, method, None)

    def _check_in(
        self,
        user: User,
        occurrence_id: UUID,
        method: VerificationMethod,
        gather: Callable[[int], Evidence],
    ) -> OccurrenceRow:
        # One lock per user, always taken first: two taps queue up, no deadlocks.
        lock_user(self._db, user.id)
        occurrence = self._mine(user, occurrence_id)
        steps = self._open_steps(user, occurrence, method)
        if not steps:
            return occurrence  # a retry: same answer, nothing happens twice

        evidence = gather(steps[0].needs)
        result = self._verifiers.for_method(method).verify(evidence)
        self._record(occurrence, method, result, evidence.sentence)
        if result.status is not Status.ACCEPTED:
            self._db.commit()  # keep the record of the attempt
            raise CheckRejected("; ".join(result.reasons))
        self._complete(user.id, steps, method, evidence.units)
        self._db.commit()
        return occurrence

    def _complete(
        self,
        user_id: UUID,
        steps: list[Step],
        method: VerificationMethod,
        units: int | None,
    ) -> None:
        """Mark what the proof covers, and tell the listeners. No commit here."""
        for step in steps[: covered([step.needs for step in steps], units)]:
            row = step.row
            event: TaskEvent
            if isinstance(row, MakeupRow):
                row.status, row.resolved_at = MakeupStatus.DONE, self._now()
                event = MakeupCompleted(user_id, row.missed_occurrence_id)
            else:
                row.status = OccurrenceStatus.COMPLETED
                row.completed_at = self._now()
                row.completed_via = method
                event = QuestCompleted(user_id, row.id)
            self._db.flush()
            # The ledger pays inside this transaction: done and paid, or neither.
            self._bus.publish(event)

    def _mine(self, user: User, occurrence_id: UUID) -> OccurrenceRow:
        # populate_existing: read the row again now that we hold the lock
        row = self._db.get(OccurrenceRow, occurrence_id, populate_existing=True)
        owned_or_404(row.quest if row else None, user.id)
        assert row is not None
        return row

    def _open_steps(
        self, user: User, occurrence: OccurrenceRow, method: VerificationMethod
    ) -> list[Step]:
        """What this check-in can complete now. Empty: it's all done already."""
        quest = occurrence.quest
        if quest.verification_method != method:
            raise WrongMethod()
        today = local_day(self._now(), user.timezone)
        needs = units_needed(method, quest.target_count)
        steps: list[Step] = []
        if occurrence.status == OccurrenceStatus.PENDING:
            if occurrence.local_date != today:
                raise NotToday()
            steps.append(Step(occurrence, needs))
        if makeup := self._makeup(occurrence, today):
            steps.append(Step(makeup, needs))
        if not steps and not self._finished(occurrence):
            raise NotToday()
        return steps

    def _makeup(self, occurrence: OccurrenceRow, today: date) -> MakeupRow | None:
        """A makeup that is open today: carried along, or on a card of its own."""
        makeup = (
            self._quests.makeup_of(occurrence.id)
            if occurrence.status == OccurrenceStatus.MISSED
            else self._quests.makeup_merged_into(occurrence.id)
        )
        if makeup is None or makeup.due_date != today:
            return None
        return makeup if makeup.status == MakeupStatus.PENDING else None

    def _finished(self, occurrence: OccurrenceRow) -> bool:
        makeup = self._quests.makeup_of(occurrence.id)
        return occurrence.status == OccurrenceStatus.COMPLETED or (
            makeup is not None and makeup.status == MakeupStatus.DONE
        )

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
