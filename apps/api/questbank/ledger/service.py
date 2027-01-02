from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from questbank.errors import AppError, Conflict, Forbidden, NotFound
from questbank.identity.domain import User
from questbank.ledger.domain import Account, InsufficientFunds
from questbank.ledger.models import PledgeQuestRow, PledgeRow
from questbank.ledger.money import Money
from questbank.ledger.pledge import Pledge
from questbank.ledger.policy import EqualSplit, PayoutPolicy, WeightedSplit
from questbank.ledger.repository import LedgerRepository, Memo, transfer
from questbank.ownership import owned_or_404
from questbank.quests.domain import Quest, local_day
from questbank.quests.models import OccurrenceRow
from questbank.quests.repository import QuestRepository
from questbank.quests.task_types import VerificationMethod


class ActivePledgeExists(Conflict):
    code = "active_pledge_exists"
    message = "You already have an active pledge"


class InsufficientWallet(Conflict):
    code = "insufficient_wallet"


class MoneyStakeOff(Forbidden):
    """403, not 404: you may know that the feature exists."""

    code = "money_stake_off"
    message = "Turn the money stake on in your profile first"


class PracticeWeek(Conflict):
    code = "practice_week"
    message = "You're in your practice week. End it first to use real stakes"


class BadPledge(AppError):
    status_code = 422
    code = "bad_pledge"


class HonorNotAccepted(AppError):
    """Nobody can check these tasks, so the person has to know what they agree to."""

    status_code = 422
    code = "honor_not_accepted"
    message = "Some of these quests are on the honor system. Tick the box to go on"


class NothingScheduled(AppError):
    status_code = 422
    code = "no_occurrences_in_period"
    message = "These quests have no days in this period"


@dataclass(frozen=True)
class PlannedShare:
    day: date
    quest: Quest
    amount: Money


@dataclass(frozen=True)
class PledgeTerms:
    amount: Money
    first: date
    last: date
    quest_ids: frozenset[UUID] | None = None  # None means all active quests
    weights: Mapping[UUID, int] = field(default_factory=dict)
    screen_time: bool = False
    honor_ok: bool = False

    def weight(self, quest_id: UUID) -> int:
        return self.weights.get(quest_id, 1)

    def policy(self) -> PayoutPolicy:
        return WeightedSplit() if self.weights else EqualSplit()


class PledgeService:
    def __init__(self, db: Session, now: Callable[[], datetime]) -> None:
        self._db = db
        self._ledger = LedgerRepository(db)
        self._quests = QuestRepository(db)
        self._now = now

    def preview(self, user: User, terms: PledgeTerms) -> list[PlannedShare]:
        """What each task would be worth. Saves nothing."""
        self._check_rules(user, terms)
        total = terms.amount + self._rollover_for(user, terms)
        days = self._scheduled(user, terms)
        weights = [terms.weight(quest.id) for _, quest in days]
        shares = terms.policy().shares(total, weights)
        return [
            PlannedShare(day, quest, share)
            for (day, quest), share in zip(days, shares, strict=True)
        ]

    def lock(self, user: User, terms: PledgeTerms, key: str) -> PledgeRow:
        self._ledger.lock_user(user.id)  # one money change at a time per user
        if done := self._by_key(user.id, key):
            return done
        if terms.amount.cents and not user.money_stake_enabled:
            raise MoneyStakeOff()
        if user.in_practice_week(local_day(self._now(), user.timezone)):
            raise PracticeWeek()
        plan = self.preview(user, terms)
        if not terms.honor_ok and any(
            p.quest.verification_method == VerificationMethod.HONOR for p in plan
        ):
            raise HonorNotAccepted()
        rollover = self._rollover_for(user, terms)
        pledge = self._save_pledge(user, terms, key, rollover)
        try:
            if terms.amount.cents:
                transfer(
                    self._ledger,
                    user.id,
                    f"lock:{pledge.id}",
                    terms.amount,
                    Account.WALLET,
                    Account.LOCKED,
                    Memo("Pledge locked", pledge.id),
                )
        except InsufficientFunds as error:
            self._db.rollback()
            wallet = self._ledger.balance(user.id, Account.WALLET)
            raise InsufficientWallet(
                f"You only have {Money(wallet)} available"
            ) from error
        if rollover.cents:  # always all of it: no deadline, and no way around it
            transfer(
                self._ledger,
                user.id,
                f"rollover:{pledge.id}",
                rollover,
                Account.ROLLOVER_PENDING,
                Account.LOCKED,
                Memo("Rolled over from your last pledge", pledge.id),
            )
        self._put_shares_on_days(pledge, plan, terms)
        self._db.commit()
        return pledge

    def rollover(self, user: User) -> Money:
        """What earlier pledges left behind. The next pledge takes it in."""
        return Money(self._ledger.balance(user.id, Account.ROLLOVER_PENDING))

    def _rollover_for(self, user: User, terms: PledgeTerms) -> Money:
        """Only a pledge with money takes it in."""
        return self.rollover(user) if terms.amount.cents else Money(0)

    def get(self, user: User, pledge_id: UUID) -> PledgeRow:
        return owned_or_404(self._db.get(PledgeRow, pledge_id), user.id)

    def list_for(self, user: User) -> Sequence[PledgeRow]:
        stmt = select(PledgeRow).where(PledgeRow.user_id == user.id)
        return self._db.scalars(stmt.order_by(PledgeRow.created_at.desc())).all()

    def _check_rules(self, user: User, terms: PledgeTerms) -> None:
        if terms.first < local_day(self._now(), user.timezone):
            raise BadPledge("A pledge can't start in the past")
        try:  # the domain's rules: amount above zero, 7 to 60 days
            Pledge(
                0,
                terms.amount,
                terms.first,
                terms.last,
                screen_time=terms.screen_time,
            )
        except ValueError as error:
            raise BadPledge(str(error)) from error

    def _scheduled(self, user: User, terms: PledgeTerms) -> list[tuple[date, Quest]]:
        quests = {q.id: q for q in self._quests.active(user.id)}
        if terms.quest_ids is not None:
            if not terms.quest_ids <= quests.keys():
                raise NotFound()  # archived, unknown or somebody else's
            quests = {i: quests[i] for i in terms.quest_ids}
        length = (terms.last - terms.first).days + 1
        over = self._quests.not_pending(quests.keys(), terms.first, terms.last)
        over |= self._quests.frozen(quests.keys())
        days = [
            (day, quest)
            for quest in quests.values()
            for day in quest.due_days(terms.first, length)
            if (quest.id, day) not in over  # done before the pledge: no money on it
        ]
        if not days:
            raise NothingScheduled()
        return sorted(days, key=lambda d: (d[0], d[1].created_at, d[1].id))

    def _save_pledge(
        self, user: User, terms: PledgeTerms, key: str, rollover: Money
    ) -> PledgeRow:
        pledge = PledgeRow(
            id=uuid4(),
            user_id=user.id,
            money_cents=terms.amount.cents,
            rollover_cents=rollover.cents,
            screen_time_enabled=terms.screen_time,
            starts_on=terms.first,
            ends_on=terms.last,
            status="active",
            idempotency_key=key,
        )
        self._db.add(pledge)
        try:
            self._db.flush()
        except IntegrityError as error:  # uq_pledges_one_active
            self._db.rollback()
            raise ActivePledgeExists() from error
        return pledge

    def _put_shares_on_days(
        self, pledge: PledgeRow, plan: list[PlannedShare], terms: PledgeTerms
    ) -> None:
        quest_ids = {p.quest.id for p in plan}
        self._db.add_all(
            PledgeQuestRow(pledge_id=pledge.id, quest_id=q, weight=terms.weight(q))
            for q in quest_ids
        )
        self._quests.add_occurrences((p.quest.id, p.day) for p in plan)
        rows = self._db.scalars(
            select(OccurrenceRow).where(
                OccurrenceRow.quest_id.in_(quest_ids),
                OccurrenceRow.local_date.between(pledge.starts_on, pledge.ends_on),
            )
        )
        by_day = {(row.quest_id, row.local_date): row for row in rows}
        for planned in plan:
            row = by_day[planned.quest.id, planned.day]
            row.pledge_id, row.share_cents = pledge.id, planned.amount.cents or None

    def _by_key(self, user_id: UUID, key: str) -> PledgeRow | None:
        return self._db.scalar(
            select(PledgeRow).where(
                PledgeRow.user_id == user_id, PledgeRow.idempotency_key == key
            )
        )


def has_active_pledge(db: Session, user_id: UUID) -> bool:
    stmt = select(PledgeRow.id).where(
        PledgeRow.user_id == user_id, PledgeRow.status.in_(["active", "closing"])
    )
    return db.scalars(stmt.limit(1)).first() is not None


def period_percent(pledge: PledgeRow, today: date) -> int:
    """How much of the pledge's time has passed."""
    length = (pledge.ends_on - pledge.starts_on + timedelta(days=1)).days
    passed = (today - pledge.starts_on).days
    return max(0, min(100, passed * 100 // length))
