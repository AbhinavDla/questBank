"""Is the money right? Run it after restoring a backup, or whenever in doubt.

python -m questbank.check_ledger
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from questbank.db import SessionLocal
from questbank.ledger.domain import Account
from questbank.ledger.models import LedgerEntryRow, LedgerTransactionRow


def problems(db: Session) -> list[str]:
    total = func.sum(LedgerEntryRow.amount_cents)
    unbalanced = db.execute(
        select(LedgerEntryRow.transaction_id, total)
        .group_by(LedgerEntryRow.transaction_id)
        .having(total != 0)
    )
    below_zero = db.execute(
        select(LedgerTransactionRow.user_id, LedgerEntryRow.account, total)
        .join(LedgerTransactionRow)
        .where(LedgerEntryRow.account != Account.EXTERNAL)
        .group_by(LedgerTransactionRow.user_id, LedgerEntryRow.account)
        .having(total < 0)
    )
    return [f"transaction {id} is off by {cents} cents" for id, cents in unbalanced] + [
        f"user {user}: {account} is at {cents} cents"
        for user, account, cents in below_zero
    ]


if __name__ == "__main__":
    with SessionLocal() as db:
        found = problems(db)
    print("\n".join(found) or "Every transaction adds up to zero")
    raise SystemExit(bool(found))
