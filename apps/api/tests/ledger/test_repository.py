from datetime import date
from uuid import UUID, uuid4

import pytest
from sqlalchemy import update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from questbank.identity.models import UserRow
from questbank.ledger.domain import Account, InsufficientFunds
from questbank.ledger.models import LedgerEntryRow, PledgeRow
from questbank.ledger.money import Money
from questbank.ledger.repository import LedgerRepository, Memo, transfer


def add_user(session: Session) -> UUID:
    user_id = uuid4()
    session.add(
        UserRow(
            id=user_id,
            email=f"{user_id}@example.com",
            password_hash="x",
            display_name="U",
            timezone="UTC",
        )
    )
    session.flush()
    return user_id


def test_locking_moves_money_once(session: Session) -> None:
    repo, user = LedgerRepository(session), add_user(session)
    transfer(repo, user, "deposit:1", Money(10000), Account.EXTERNAL, Account.WALLET)

    first = transfer(repo, user, "lock:1", Money(6000), Account.WALLET, Account.LOCKED)
    retry = transfer(repo, user, "lock:1", Money(6000), Account.WALLET, Account.LOCKED)

    assert (first, retry) == (True, False)
    assert repo.balance(user, Account.WALLET) == 4000
    assert repo.balance(user, Account.LOCKED) == 6000


def test_cannot_lock_more_than_the_wallet_holds(session: Session) -> None:
    repo, user = LedgerRepository(session), add_user(session)
    with pytest.raises(InsufficientFunds):
        transfer(repo, user, "lock:1", Money(1), Account.WALLET, Account.LOCKED)


def test_entries_cannot_be_edited(session: Session) -> None:
    repo, user = LedgerRepository(session), add_user(session)
    transfer(repo, user, "deposit:1", Money(500), Account.EXTERNAL, Account.WALLET)
    with pytest.raises(DBAPIError, match="append-only"):
        session.execute(update(LedgerEntryRow).values(amount_cents=999999))


def test_one_pledge_cannot_spend_anothers_money(session: Session) -> None:
    repo, user = LedgerRepository(session), add_user(session)
    old, new = _pledge(user, "closing"), _pledge(user, "active")
    session.add_all([old, new])
    session.flush()
    memo = Memo("", new.id)
    transfer(repo, user, "1", Money(500), Account.EXTERNAL, Account.LOCKED, memo)
    with pytest.raises(InsufficientFunds):
        memo = Memo("", old.id)
        transfer(repo, user, "2", Money(1), Account.LOCKED, Account.AT_RISK, memo)


def test_database_allows_only_one_active_pledge(session: Session) -> None:
    user = add_user(session)
    for status in ("completed", "active"):  # history is fine, one active is fine
        session.add(_pledge(user, status))
    session.flush()
    session.add(_pledge(user, "active"))
    with pytest.raises(IntegrityError):
        session.flush()


def _pledge(user_id: UUID, status: str) -> PledgeRow:
    return PledgeRow(
        user_id=user_id,
        money_cents=5000,
        starts_on=date(2027, 1, 11),
        ends_on=date(2027, 1, 17),
        status=status,
    )
