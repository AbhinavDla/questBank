"""Money as whole cents. Never a float."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    cents: int

    def __post_init__(self) -> None:
        if type(self.cents) is not int:
            raise TypeError("cents must be an int")
        if self.cents < 0:
            raise ValueError("Money can't be negative")

    def __add__(self, other: Money) -> Money:
        return Money(self.cents + other.cents)

    def __sub__(self, other: Money) -> Money:
        return Money(self.cents - other.cents)

    def split(self, parts: int) -> list[Money]:
        """Equal shares; leftover cents go one each to the last shares."""
        if parts < 1:
            raise ValueError("parts must be at least 1")
        base, leftover = divmod(self.cents, parts)
        return [
            Money(base + 1 if i >= parts - leftover else base) for i in range(parts)
        ]

    def split_weighted(self, weights: list[int]) -> list[Money]:
        """Shares in proportion to weights; same leftover rule as split."""
        if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
            raise ValueError("weights must be non-negative with a positive total")
        total = sum(weights)
        shares = [self.cents * w // total for w in weights]
        leftover = self.cents - sum(shares)
        for i in range(len(shares) - leftover, len(shares)):
            shares[i] += 1
        return [Money(s) for s in shares]

    def __str__(self) -> str:
        dollars, cents = divmod(self.cents, 100)
        return f"${dollars:,}.{cents:02d}"
