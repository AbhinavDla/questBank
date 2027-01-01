"""The end of a pledge: every cent leaves the pledge's own accounts."""

import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session, sessionmaker

from questbank.identity.models import UserRow
from questbank.ledger.domain import Account
from questbank.ledger.models import PledgeRow
from questbank.ledger.money import Money
from questbank.ledger.pledge import PledgeStatus
from questbank.ledger.repository import LedgerRepository, Memo, transfer
from questbank.quests.models import MakeupRow, OccurrenceRow
from questbank.quests.settlement import open_day

log = logging.getLogger("questbank.closing")
RUNNING = (PledgeStatus.ACTIVE, PledgeStatus.CLOSING)


def close_finished(sessions: sessionmaker[Session], now: datetime) -> None:
    with sessions() as db:
        over = db.execute(
            select(PledgeRow.id, PledgeRow.user_id)
            .join(UserRow, PledgeRow.user_id == UserRow.id)
            .where(PledgeRow.status.in_(RUNNING), PledgeRow.ends_on < open_day(now))
        ).all()
    for pledge_id, user_id in over:
        with sessions.begin() as db:
            _close(db, pledge_id, user_id)


def _close(db: Session, pledge_id: UUID, user_id: UUID) -> None:
    repo = LedgerRepository(db)
    repo.lock_user(user_id)
    pledge = db.get_one(PledgeRow, pledge_id)
    if pledge.status not in RUNNING:
        return
    if _has_open_tasks(db, pledge_id):
        pledge.status = PledgeStatus.CLOSING  # one more night for the last makeups
        return
    balances = repo.balances(user_id, pledge_id)
    if balances[Account.LOCKED] or balances[Account.AT_RISK]:
        # Must never happen. Stop here, so that a person looks at it.
        log.error("money left in a pledge", extra={"fields": {"id": str(pledge_id)}})
        return
    pledge.status = PledgeStatus.COMPLETED
    empty_into_wallet(repo, user_id, pledge_id)


def empty_into_wallet(repo: LedgerRepository, user_id: UUID, pledge_id: UUID) -> None:
    """Earned money goes home. Forfeited money waits for the next pledge."""
    balances = repo.balances(user_id, pledge_id)
    for source, target, said in (
        (Account.EARNED_BACK, Account.WALLET, "Pledge finished: back in your wallet"),
        (
            Account.FORFEITED,
            Account.ROLLOVER_PENDING,
            "Pledge finished: waiting for your next pledge",
        ),
    ):
        if cents := balances[source]:
            key = f"close:{source}:{pledge_id}"
            memo = Memo(said, pledge_id)
            transfer(repo, user_id, key, Money(cents), source, target, memo)


def _has_open_tasks(db: Session, pledge_id: UUID) -> bool:
    makeup_open = exists().where(
        MakeupRow.missed_occurrence_id == OccurrenceRow.id,
        MakeupRow.status == "pending",
    )
    stmt = select(OccurrenceRow.id).where(
        OccurrenceRow.pledge_id == pledge_id,
        or_(OccurrenceRow.status == "pending", makeup_open),
    )
    return db.scalars(stmt.limit(1)).first() is not None
