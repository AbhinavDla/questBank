from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload, selectinload

from questbank.identity.repository import lock_user
from questbank.ledger.domain import (
    Account,
    InsufficientFunds,
    LedgerTransaction,
    move,
)
from questbank.ledger.models import LedgerEntryRow, LedgerTransactionRow
from questbank.ledger.money import Money
from questbank.pagination import PageQuery
from questbank.quests.models import OccurrenceRow


@dataclass(frozen=True)
class Memo:
    """What a movement is about, for the history page and per-pledge balances."""

    description: str = ""
    pledge_id: UUID | None = None
    occurrence_id: UUID | None = None


class LedgerRepository:
    """Never commits. The service decides what belongs in one transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_user(self, user_id: UUID) -> None:
        """Queue behind any other money change for this user."""
        lock_user(self._session, user_id)

    def post(self, user_id: UUID, txn: LedgerTransaction, memo: Memo) -> bool:
        """Save once per key. True if this call moved the money."""
        new_id = self._session.scalar(
            insert(LedgerTransactionRow)
            .values(
                id=uuid4(),
                user_id=user_id,
                idempotency_key=txn.key,
                description=memo.description,
                pledge_id=memo.pledge_id,
                occurrence_id=memo.occurrence_id,
            )
            .on_conflict_do_nothing()
            .returning(LedgerTransactionRow.id)
        )
        if new_id is None:
            return False
        self._session.add_all(
            LedgerEntryRow(
                transaction_id=new_id,
                account=e.account,
                amount_cents=e.signed_cents(),
            )
            for e in txn.entries
        )
        self._session.flush()
        return True

    def balance(
        self, user_id: UUID, account: Account, pledge_id: UUID | None = None
    ) -> int:
        """All of the user's money in an account, or only one pledge's part."""
        stmt = (
            select(func.coalesce(func.sum(LedgerEntryRow.amount_cents), 0))
            .join(LedgerTransactionRow)
            .where(
                LedgerTransactionRow.user_id == user_id,
                LedgerEntryRow.account == account,
            )
        )
        if pledge_id is not None:
            stmt = stmt.where(LedgerTransactionRow.pledge_id == pledge_id)
        return int(self._session.scalar(stmt) or 0)

    def balances(
        self, user_id: UUID, pledge_id: UUID | None = None
    ) -> dict[Account, int]:
        """Every account at once: one query instead of six."""
        stmt = (
            select(LedgerEntryRow.account, func.sum(LedgerEntryRow.amount_cents))
            .join(LedgerTransactionRow)
            .where(LedgerTransactionRow.user_id == user_id)
            .group_by(LedgerEntryRow.account)
        )
        if pledge_id is not None:
            stmt = stmt.where(LedgerTransactionRow.pledge_id == pledge_id)
        found: dict[Account, int] = defaultdict(int)
        for account, cents in self._session.execute(stmt):
            found[Account(account)] = int(cents)
        return found

    def paid_into(
        self, user_id: UUID, account: Account, pledge_id: UUID | None = None
    ) -> int:
        """All that ever went in, even if it has moved on since."""
        stmt = (
            select(func.coalesce(func.sum(LedgerEntryRow.amount_cents), 0))
            .join(LedgerTransactionRow)
            .where(
                LedgerTransactionRow.user_id == user_id,
                LedgerEntryRow.account == account,
                LedgerEntryRow.amount_cents > 0,
            )
        )
        if pledge_id is not None:
            stmt = stmt.where(LedgerTransactionRow.pledge_id == pledge_id)
        return int(self._session.scalar(stmt) or 0)

    def has(self, user_id: UUID, key: str) -> bool:
        stmt = select(LedgerTransactionRow.id).where(
            LedgerTransactionRow.user_id == user_id,
            LedgerTransactionRow.idempotency_key == key,
        )
        return self._session.scalar(stmt) is not None

    def history(
        self, user_id: UUID, query: PageQuery
    ) -> Sequence[LedgerTransactionRow]:
        """Newest first, with the entries loaded in one extra query."""
        stmt = (
            select(LedgerTransactionRow)
            .where(LedgerTransactionRow.user_id == user_id)
            .options(
                selectinload(LedgerTransactionRow.entries),
                joinedload(LedgerTransactionRow.occurrence).joinedload(
                    OccurrenceRow.quest
                ),
            )
        )
        stmt = query.apply(
            stmt, LedgerTransactionRow.created_at, LedgerTransactionRow.id
        )
        return self._session.scalars(stmt).all()


SHARED_ACROSS_PLEDGES = {Account.WALLET, Account.ROLLOVER_PENDING}


def transfer(
    repo: LedgerRepository,
    user_id: UUID,
    key: str,
    amount: Money,
    source: Account,
    target: Account,
    memo: Memo = Memo(),  # noqa: B008  (frozen, so sharing one is safe)
) -> bool:
    """Check, then move, with nobody able to slip in between."""
    repo.lock_user(user_id)
    if repo.has(user_id, key):
        return False  # a retry: already done, so don't re-check the balance
    pledge_id = None if source in SHARED_ACROSS_PLEDGES else memo.pledge_id
    if (
        source is not Account.EXTERNAL
        and repo.balance(user_id, source, pledge_id) < amount.cents
    ):
        raise InsufficientFunds(f"{source} has less than {amount}")
    return repo.post(user_id, move(key, amount, source, target), memo)
