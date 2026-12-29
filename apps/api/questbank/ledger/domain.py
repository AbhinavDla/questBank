"""The ledger: double-entry, append-only, whole cents. No database."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from questbank.ledger.money import Money


class Account(StrEnum):
    EXTERNAL = "external"  # money outside QuestBank (the user's bank)
    WALLET = "wallet"
    LOCKED = "locked"
    AT_RISK = "at_risk"
    EARNED_BACK = "earned_back"
    FORFEITED = "forfeited"
    ROLLOVER_PENDING = "rollover_pending"


class Side(StrEnum):
    DEBIT = "debit"  # money goes INTO the account
    CREDIT = "credit"  # money comes OUT of the account


class LedgerError(Exception):
    """Base class, so callers can catch every ledger rule at once."""


class UnbalancedTransaction(LedgerError):
    pass


class InsufficientFunds(LedgerError):
    pass


class InsufficientLocked(LedgerError):
    pass


class InsufficientAtRisk(LedgerError):
    pass


@dataclass(frozen=True)
class Entry:
    account: Account
    side: Side
    amount: Money

    def signed_cents(self) -> int:
        return self.amount.cents if self.side is Side.DEBIT else -self.amount.cents


@dataclass(frozen=True)
class LedgerTransaction:
    key: str  # idempotency key, e.g. "release:{occurrence_id}"
    entries: tuple[Entry, ...]

    def __post_init__(self) -> None:
        if not self.key:
            raise ValueError("a transaction needs an idempotency key")
        if len(self.entries) < 2:
            raise UnbalancedTransaction("a transaction needs at least two entries")
        if sum(e.signed_cents() for e in self.entries) != 0:
            raise UnbalancedTransaction("debits and credits must be equal")


def move(
    key: str, amount: Money, source: Account, target: Account
) -> LedgerTransaction:
    """One amount from one account to another: the shape of every money rule."""
    if amount.cents == 0:
        raise ValueError("moving $0.00 is not a transaction")
    return LedgerTransaction(
        key=key,
        entries=(
            Entry(source, Side.CREDIT, amount),
            Entry(target, Side.DEBIT, amount),
        ),
    )


class Ledger:
    """In-memory and append-only: transactions are added, never changed."""

    def __init__(self) -> None:
        self._transactions: dict[str, LedgerTransaction] = {}

    def post(self, txn: LedgerTransaction) -> LedgerTransaction:
        """Add a transaction. Posting the same key twice changes nothing."""
        existing = self._transactions.get(txn.key)
        if existing is not None:
            return existing
        self._transactions[txn.key] = txn
        return txn

    def balance(self, account: Account) -> int:
        """Signed cents. Only EXTERNAL can go below zero."""
        return sum(
            e.signed_cents()
            for t in self._transactions.values()
            for e in t.entries
            if e.account is account
        )

    def __len__(self) -> int:
        return len(self._transactions)

    # The money rules. Each checks the balance, then posts one transaction.

    def deposit(self, amount: Money, key: str) -> LedgerTransaction:
        return self.post(move(key, amount, Account.EXTERNAL, Account.WALLET))

    def lock(self, amount: Money, key: str) -> LedgerTransaction:
        if (
            key not in self._transactions
            and self.balance(Account.WALLET) < amount.cents
        ):
            raise InsufficientFunds(f"wallet has less than {amount}")
        return self.post(move(key, amount, Account.WALLET, Account.LOCKED))

    def release(self, amount: Money, key: str) -> LedgerTransaction:
        if (
            key not in self._transactions
            and self.balance(Account.LOCKED) < amount.cents
        ):
            raise InsufficientLocked(f"less than {amount} is locked")
        return self.post(move(key, amount, Account.LOCKED, Account.EARNED_BACK))

    def hold_at_risk(self, amount: Money, key: str) -> LedgerTransaction:
        if (
            key not in self._transactions
            and self.balance(Account.LOCKED) < amount.cents
        ):
            raise InsufficientLocked(f"less than {amount} is locked")
        return self.post(move(key, amount, Account.LOCKED, Account.AT_RISK))

    def forfeit(self, amount: Money, key: str) -> LedgerTransaction:
        if (
            key not in self._transactions
            and self.balance(Account.AT_RISK) < amount.cents
        ):
            raise InsufficientAtRisk(f"less than {amount} is at risk")
        return self.post(move(key, amount, Account.AT_RISK, Account.FORFEITED))
