from collections.abc import Sequence
from typing import Protocol

from questbank.ledger.money import Money


class PayoutPolicy(Protocol):
    def shares(self, amount: Money, weights: Sequence[int]) -> list[Money]:
        """One share per scheduled task, in date order."""
        ...


class EqualSplit:
    def shares(self, amount: Money, weights: Sequence[int]) -> list[Money]:
        return amount.split(len(weights))


class WeightedSplit:
    """PL-6: a task with weight 2 carries twice the money of weight 1."""

    def shares(self, amount: Money, weights: Sequence[int]) -> list[Money]:
        return amount.split_weighted(list(weights))


def respread(frozen: Money, waiting: Sequence[Money]) -> list[Money]:
    """A frozen day's money moves onto the days still to come."""
    extra = frozen.split(len(waiting))
    return [share + more for share, more in zip(waiting, extra, strict=True)]
