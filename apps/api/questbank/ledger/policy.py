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
