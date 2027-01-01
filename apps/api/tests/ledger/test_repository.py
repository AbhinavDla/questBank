import threading
from collections.abc import Iterator
from datetime import date
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, delete, select, text, update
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


@pytest.fixture
def committed_user(engine: Engine) -> Iterator[UUID]:
    """A race needs two real connections, so this data is really committed."""
    with Session(engine) as db:
        user = add_user(db)
        repo = LedgerRepository(db)
        transfer(repo, user, "d", Money(5000), Account.EXTERNAL, Account.LOCKED)
        db.commit()
    yield user
    with Session(engine) as db:
        # TRUNCATE is the one way past the append-only trigger. Tests only.
        db.execute(text("TRUNCATE ledger_entries, ledger_transactions CASCADE"))
        db.execute(delete(UserRow).where(UserRow.id == user))
        db.commit()


def test_two_threads_release_one_share_once(
    engine: Engine, committed_user: UUID
) -> None:
    start_together = threading.Barrier(2)
    moved: list[bool] = []

    def release() -> None:
        with Session(engine) as db:
            start_together.wait()
            moved.append(
                transfer(
                    LedgerRepository(db),
                    committed_user,
                    "release:occurrence-1",
                    Money(417),
                    Account.LOCKED,
                    Account.EARNED_BACK,
                )
            )
            db.commit()

    threads = [threading.Thread(target=release) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert sorted(moved) == [False, True]
    with Session(engine) as db:
        repo = LedgerRepository(db)
        assert repo.balance(committed_user, Account.EARNED_BACK) == 417
        rows = db.scalars(select(LedgerEntryRow)).all()
        assert sum(r.amount_cents for r in rows) == 0
