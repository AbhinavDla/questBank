import pytest

from questbank.ledger.domain import (
    Account,
    Entry,
    InsufficientAtRisk,
    InsufficientFunds,
    InsufficientLocked,
    Ledger,
    LedgerTransaction,
    Side,
    UnbalancedTransaction,
    move,
)
from questbank.ledger.money import Money


@pytest.fixture
def ledger() -> Ledger:
    led = Ledger()
    led.deposit(Money(10_000), key="deposit:1")  # $100 in the wallet
    return led


def test_unbalanced_transaction_is_rejected() -> None:
    with pytest.raises(UnbalancedTransaction):
        LedgerTransaction(
            key="bad",
            entries=(
                Entry(Account.WALLET, Side.CREDIT, Money(500)),
                Entry(Account.LOCKED, Side.DEBIT, Money(400)),
            ),
        )


def test_one_entry_is_not_a_transaction() -> None:
    with pytest.raises(UnbalancedTransaction):
        LedgerTransaction(
            key="k", entries=(Entry(Account.WALLET, Side.DEBIT, Money(1)),)
        )


def test_transaction_needs_a_key() -> None:
    with pytest.raises(ValueError):
        move("", Money(100), Account.WALLET, Account.LOCKED)


def test_moving_zero_is_rejected() -> None:
    with pytest.raises(ValueError):
        move("k", Money(0), Account.WALLET, Account.LOCKED)


def test_lock_50_from_100_wallet(ledger: Ledger) -> None:
    ledger.lock(Money(5_000), key="lock:pledge-1")
    assert ledger.balance(Account.WALLET) == 5_000
    assert ledger.balance(Account.LOCKED) == 5_000


def test_cannot_lock_more_than_the_wallet(ledger: Ledger) -> None:
    with pytest.raises(InsufficientFunds):
        ledger.lock(Money(10_001), key="lock:too-much")
    assert ledger.balance(Account.WALLET) == 10_000  # nothing moved


def test_release_moves_locked_to_earned_back(ledger: Ledger) -> None:
    ledger.lock(Money(3_000), key="lock:p1")
    ledger.release(Money(1_000), key="release:occ-1")
    assert ledger.balance(Account.LOCKED) == 2_000
    assert ledger.balance(Account.EARNED_BACK) == 1_000


def test_releasing_more_than_locked_raises(ledger: Ledger) -> None:
    ledger.lock(Money(1_000), key="lock:p1")
    with pytest.raises(InsufficientLocked):
        ledger.release(Money(1_001), key="release:occ-1")


def test_forfeit_moves_at_risk_to_forfeited_only(ledger: Ledger) -> None:
    ledger.lock(Money(3_000), key="lock:p1")
    ledger.release(Money(1_000), key="release:occ-1")
    ledger.hold_at_risk(Money(1_000), key="at_risk:occ-2")
    ledger.forfeit(Money(1_000), key="forfeit:occ-2")
    assert ledger.balance(Account.AT_RISK) == 0
    assert ledger.balance(Account.FORFEITED) == 1_000
    assert ledger.balance(Account.EARNED_BACK) == 1_000  # untouched


def test_cannot_forfeit_more_than_at_risk(ledger: Ledger) -> None:
    ledger.lock(Money(1_000), key="lock:p1")
    with pytest.raises(InsufficientAtRisk):
        ledger.forfeit(Money(1), key="forfeit:occ-1")


def test_same_key_twice_posts_once(ledger: Ledger) -> None:
    ledger.lock(Money(3_000), key="lock:p1")
    ledger.release(Money(1_000), key="release:occ-1")
    ledger.release(Money(1_000), key="release:occ-1")  # a retry
    assert ledger.balance(Account.EARNED_BACK) == 1_000
    assert len(ledger) == 3  # deposit, lock, one release


def test_retry_succeeds_even_after_the_money_moved(ledger: Ledger) -> None:
    ledger.lock(Money(10_000), key="lock:p1")  # wallet now empty
    ledger.lock(Money(10_000), key="lock:p1")  # retry must not raise
    assert ledger.balance(Account.LOCKED) == 10_000


def test_money_is_never_created_or_lost(ledger: Ledger) -> None:
    ledger.lock(Money(6_000), key="lock:p1")
    ledger.release(Money(2_000), key="release:a")
    ledger.hold_at_risk(Money(2_000), key="at_risk:b")
    ledger.forfeit(Money(1_000), key="forfeit:b")
    assert sum(ledger.balance(a) for a in Account) == 0
