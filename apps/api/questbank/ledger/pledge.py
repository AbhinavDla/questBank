"""Pledge rules, checked in plain Python before anything is saved."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from questbank.ledger.money import Money

MIN_DAYS = 7
MAX_DAYS = 60


class PledgeStatus(StrEnum):
    ACTIVE = "active"
    CLOSING = "closing"
    COMPLETED = "completed"
    UNLOCKED_EARLY = "unlocked_early"


class PledgeAlreadyActive(Exception):
    pass


@dataclass(frozen=True)
class Pledge:
    user_id: int
    amount: Money
    start: date
    end: date
    status: PledgeStatus = PledgeStatus.ACTIVE
    screen_time: bool = False

    def __post_init__(self) -> None:
        if self.amount.cents <= 0 and not self.screen_time:
            raise ValueError("a pledge needs an amount above $0.00, or screen time")
        if self.end <= self.start:
            raise ValueError("a pledge must end after it starts")
        days = (self.end - self.start).days + 1  # both ends count
        if not MIN_DAYS <= days <= MAX_DAYS:
            raise ValueError(f"a pledge runs {MIN_DAYS} to {MAX_DAYS} days")


def open_pledge(
    user_id: int, amount: Money, start: date, end: date, existing: Iterable[Pledge]
) -> Pledge:
    """One active pledge per user."""
    if any(p.user_id == user_id and p.status is PledgeStatus.ACTIVE for p in existing):
        raise PledgeAlreadyActive("finish or close your current pledge first")
    return Pledge(user_id=user_id, amount=amount, start=start, end=end)
