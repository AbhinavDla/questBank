from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from questbank.ledger.domain import Account
from questbank.ledger.models import LedgerTransactionRow
from questbank.ledger.money import Money
from questbank.ledger.service import PledgeTerms

Cents = Annotated[int, Field(strict=True, gt=0, le=100_000)]  # at most $1,000


Weight = Annotated[int, Field(ge=1, le=5)]


class DepositIn(BaseModel):
    amount_cents: Cents


class PledgeIn(BaseModel):
    """Money, screen time, or both."""

    money_cents: Cents | Literal[0] = 0
    screen_time_enabled: bool = False
    starts_on: date
    ends_on: date
    quest_ids: frozenset[UUID] | None = Field(default=None, min_length=1)
    weights: dict[UUID, Weight] = {}  # quests not named here weigh 1
    honor_ok: bool = False  # "I understand this quest is on the honor system"

    def terms(self) -> PledgeTerms:
        return PledgeTerms(
            Money(self.money_cents),
            self.starts_on,
            self.ends_on,
            self.quest_ids,
            self.weights,
            self.screen_time_enabled,
            self.honor_ok,
        )


class PlannedShareOut(BaseModel):
    day: date
    title: str
    share_cents: int


class PreviewOut(BaseModel):
    total_cents: int
    rollover_cents: int
    shares: list[PlannedShareOut]


class UnlockIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)
    sentence: str = Field(max_length=200)


class UnlockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reason: str
    cooldown_ends_at: datetime


class FreezeIn(BaseModel):
    day: date


class FreezesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    upcoming: list[date]
    left_this_month: int


class PledgeOut(BaseModel):
    id: UUID
    status: str
    money_cents: int
    rollover_cents: int  # came from the last pledge, on top of money_cents
    screen_time_enabled: bool
    starts_on: date
    ends_on: date
    percent_of_period: int
    locked: int
    at_risk: int
    earned_back: int
    forfeited: int
    # All that ever came back or was lost. Still there when the pledge is closed
    earned_total: int
    forfeited_total: int
    unlock: UnlockOut | None  # a request that is waiting for its time to pass


class PledgeResultOut(BaseModel):
    """How a pledge went, in days and tasks. The money is in PledgeOut."""

    percent: int | None
    best_streak: int
    makeups_done: int
    quest_ids: list[UUID]  # the ones that still exist, to start again with


class SummaryOut(BaseModel):
    wallet: int
    locked: int
    at_risk: int
    earned_back: int
    forfeited: int
    rollover_pending: int

    @classmethod
    def build(cls, balances: dict[Account, int]) -> "SummaryOut":
        return cls(**{n: balances[Account(n)] for n in cls.model_fields})


class EntryOut(BaseModel):
    account: str
    amount_cents: int


def _describe(row: LedgerTransactionRow) -> str:
    """The title comes from the quest, so a deleted one can't live on in the ledger."""
    if row.occurrence is None:
        return row.description
    day = row.occurrence.local_date
    return f"{row.occurrence.quest.title}, {day:%a %b} {day.day}: {row.description}"


class TransactionOut(BaseModel):
    id: UUID
    created_at: datetime
    description: str
    entries: list[EntryOut]

    @classmethod
    def build(cls, row: LedgerTransactionRow) -> "TransactionOut":
        return cls(
            id=row.id,
            created_at=row.created_at,
            description=_describe(row),
            entries=[
                EntryOut(account=e.account, amount_cents=e.amount_cents)
                for e in row.entries
            ],
        )
