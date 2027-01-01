"""Emergency unlock: a way out that is slow on purpose."""

from collections.abc import Callable
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    select,
    text,
    update,
)
from sqlalchemy.orm import Mapped, Session, mapped_column

from questbank.db import Base
from questbank.errors import AppError, Conflict, NotFound
from questbank.identity.domain import User
from questbank.ledger.closing import RUNNING, empty_into_wallet
from questbank.ledger.domain import Account
from questbank.ledger.models import PledgeRow
from questbank.ledger.money import Money
from questbank.ledger.pledge import PledgeStatus
from questbank.ledger.repository import LedgerRepository, Memo, transfer
from questbank.ownership import owned_or_404
from questbank.quests.domain import OccurrenceStatus, local_day
from questbank.quests.makeups import MakeupStatus
from questbank.quests.models import MakeupRow, OccurrenceRow

SENTENCE = "I am choosing to give up on my goal"
COOLDOWN = timedelta(hours=24)
REPEAT_COOLDOWN = timedelta(hours=72)  # after an unlock in the last 30 days
REPEAT_WINDOW = timedelta(days=30)
FEE_PERCENT = 10


class UnlockState(StrEnum):
    COOLING_DOWN = "cooling_down"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class CooldownNotOver(Conflict):
    code = "cooldown_not_over"
    message = "You can confirm once the waiting time is over"


class UnlockClosed(Conflict):
    code = "unlock_closed"
    message = "This unlock request is already finished"


class UnlockAlreadyRequested(Conflict):
    code = "unlock_already_requested"
    message = "You already asked to unlock this pledge"


class SentenceMismatch(AppError):
    status_code = 422
    code = "sentence_mismatch"
    message = f"Type this sentence exactly: {SENTENCE}"


class UnlockRow(Base):
    """A small state machine: cooling down, then cancelled or completed."""

    __tablename__ = "unlock_requests"
    __table_args__ = (
        CheckConstraint(
            "state IN ('cooling_down', 'cancelled', 'completed')", name="state_allowed"
        ),
        Index(
            "uq_unlock_requests_one_open",
            "pledge_id",
            unique=True,
            postgresql_where=text("state = 'cooling_down'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    pledge_id: Mapped[UUID] = mapped_column(ForeignKey("pledges.id"), index=True)
    reason: Mapped[str] = mapped_column(String(200))
    state: Mapped[str] = mapped_column(Text, default=UnlockState.COOLING_DOWN)
    cooldown_ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    def cancel(self) -> None:
        self._must_be_open()
        self.state = UnlockState.CANCELLED

    def complete(self, now: datetime) -> None:
        self._must_be_open()
        if now < self.cooldown_ends_at:
            raise CooldownNotOver()
        self.state, self.completed_at = UnlockState.COMPLETED, now

    def _must_be_open(self) -> None:
        if self.state != UnlockState.COOLING_DOWN:
            raise UnlockClosed()


class UnlockService:
    def __init__(self, db: Session, now: Callable[[], datetime]) -> None:
        self._db = db
        self._ledger = LedgerRepository(db)
        self._now = now

    def request(
        self, user: User, pledge_id: UUID, reason: str, sentence: str
    ) -> UnlockRow:
        pledge = self._running(user, pledge_id)
        if sentence.strip() != SENTENCE:
            raise SentenceMismatch()
        if open_unlock(self._db, pledge.id):
            raise UnlockAlreadyRequested()
        row = UnlockRow(
            pledge_id=pledge.id,
            reason=reason,
            state=UnlockState.COOLING_DOWN,
            cooldown_ends_at=self._now() + self._cooldown(user),
        )
        self._db.add(row)
        self._db.commit()
        return row

    def cancel(self, user: User, pledge_id: UUID) -> None:
        self._open(user, pledge_id).cancel()
        self._db.commit()

    def confirm(self, user: User, pledge_id: UUID) -> PledgeRow:
        """All in one transaction: the state, the money and the tasks."""
        pledge = self._running(user, pledge_id)
        self._open(user, pledge_id).complete(self._now())
        self._pay_out(user, pledge)
        self._release_tasks(user, pledge)
        pledge.status = PledgeStatus.UNLOCKED_EARLY
        self._db.commit()
        return pledge

    def _pay_out(self, user: User, pledge: PledgeRow) -> None:
        """What's still held goes back, minus the fee. The fee isn't ours: it
        waits for the user's next pledge, like any forfeited money. Rolled-over
        money can leave this way too: the price is 10% and a day of waiting."""
        balances = self._ledger.balances(user.id, pledge.id)
        for source in (Account.LOCKED, Account.AT_RISK):
            held = balances[source]
            fee = held * FEE_PERCENT // 100  # rounds down, in the user's favour
            for verb, cents, target, said in (
                ("unlock_fee", fee, Account.FORFEITED, "Unlock fee, 10%"),
                ("unlock", held - fee, Account.WALLET, "Unlocked early"),
            ):
                if cents:
                    key = f"{verb}:{source}:{pledge.id}"
                    memo = Memo(said, pledge.id)
                    transfer(
                        self._ledger, user.id, key, Money(cents), source, target, memo
                    )
        empty_into_wallet(self._ledger, user.id, pledge.id)

    def _release_tasks(self, user: User, pledge: PledgeRow) -> None:
        """Open days up to today are excused. Later ones stay, without money."""
        today = local_day(self._now(), user.timezone)
        mine = OccurrenceRow.pledge_id == pledge.id
        pending = OccurrenceRow.status == OccurrenceStatus.PENDING
        self._db.execute(
            update(MakeupRow)
            .where(
                MakeupRow.missed_occurrence_id.in_(
                    select(OccurrenceRow.id).where(mine)
                ),
                MakeupRow.status == MakeupStatus.PENDING,
            )
            .values(status=MakeupStatus.FORGIVEN, resolved_at=self._now())
        )
        self._db.execute(
            update(OccurrenceRow)
            .where(mine, pending, OccurrenceRow.local_date <= today)
            .values(status=OccurrenceStatus.EXCUSED)
        )
        self._db.execute(
            update(OccurrenceRow)
            .where(mine, pending)
            .values(pledge_id=None, share_cents=None)
        )

    def _cooldown(self, user: User) -> timedelta:
        recent = select(UnlockRow.id).join(
            PledgeRow, UnlockRow.pledge_id == PledgeRow.id
        )
        recent = recent.where(
            PledgeRow.user_id == user.id,
            UnlockRow.completed_at > self._now() - REPEAT_WINDOW,
        )
        again = self._db.scalars(recent.limit(1)).first() is not None
        return REPEAT_COOLDOWN if again else COOLDOWN

    def _running(self, user: User, pledge_id: UUID) -> PledgeRow:
        self._ledger.lock_user(user.id)
        pledge = owned_or_404(self._db.get(PledgeRow, pledge_id), user.id)
        self._db.refresh(pledge)
        if pledge.status not in RUNNING:
            raise UnlockClosed("This pledge is already over")
        return pledge

    def _open(self, user: User, pledge_id: UUID) -> UnlockRow:
        pledge = self._running(user, pledge_id)
        if row := open_unlock(self._db, pledge.id):
            return row
        raise NotFound()


def open_unlock(db: Session, pledge_id: UUID) -> UnlockRow | None:
    return db.scalar(
        select(UnlockRow).where(
            UnlockRow.pledge_id == pledge_id,
            UnlockRow.state == UnlockState.COOLING_DOWN,
        )
    )
