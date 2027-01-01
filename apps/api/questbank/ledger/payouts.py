"""What the ledger does when a task is completed."""

from uuid import UUID

from sqlalchemy.orm import Session

from questbank.ledger.domain import Account
from questbank.ledger.money import Money
from questbank.ledger.repository import LedgerRepository, Memo, transfer
from questbank.quests.check_in import QuestCompleted
from questbank.quests.models import OccurrenceRow


def release_share(db: Session, event: QuestCompleted) -> None:
    occurrence = db.get_one(OccurrenceRow, event.occurrence_id)
    move_share(
        db, event.user_id, occurrence, "release", Account.LOCKED, Account.EARNED_BACK
    )


SAID = {"release": "earned back"}


def move_share(
    db: Session,
    user_id: UUID,
    occurrence: OccurrenceRow,
    verb: str,
    source: Account,
    target: Account,
) -> None:
    """One task's share, once per verb. A task without money moves nothing."""
    if not occurrence.share_cents:
        return
    day = f"{occurrence.local_date:%a %b} {occurrence.local_date.day}"
    transfer(
        LedgerRepository(db),
        user_id,
        f"{verb}:{occurrence.id}",
        Money(occurrence.share_cents),
        source,
        target,
        Memo(
            f"{occurrence.quest.title}, {day}: {SAID[verb]}",
            occurrence.pledge_id,
            occurrence.id,
        ),
    )
