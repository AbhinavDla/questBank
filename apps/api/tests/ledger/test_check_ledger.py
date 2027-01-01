from uuid import uuid4

from sqlalchemy.orm import Session

from questbank.check_ledger import problems
from questbank.ledger.models import LedgerEntryRow, LedgerTransactionRow
from tests.world import World


def test_a_healthy_ledger_has_no_problems(session: Session) -> None:
    world = World(session)
    world.quest("Meditate")
    world.pledge(7000)
    world.honor()
    assert problems(session) == []


def test_a_half_written_transaction_is_found(session: Session) -> None:
    world = World(session)
    broken = uuid4()
    session.add(
        LedgerTransactionRow(id=broken, user_id=world.user.id, idempotency_key="x")
    )
    session.flush()
    session.add(
        LedgerEntryRow(transaction_id=broken, account="wallet", amount_cents=-5)
    )
    session.flush()
    found = problems(session)
    assert f"transaction {broken} is off by -5 cents" in found
    assert any("wallet is at -5 cents" in line for line in found)
