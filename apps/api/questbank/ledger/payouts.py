"""What the ledger does when something happens to a task."""

from sqlalchemy.orm import Session

from questbank.ledger.domain import Account
from questbank.ledger.money import Money
from questbank.ledger.repository import LedgerRepository, Memo, transfer
from questbank.quests.events import (
    MakeupCompleted,
    MakeupFailed,
    QuestCompleted,
    QuestMissed,
    TaskEvent,
)
from questbank.quests.models import OccurrenceRow

# event: (word in the key, from, to, words in the history)
MOVES: dict[type[TaskEvent], tuple[str, Account, Account, str]] = {
    QuestCompleted: ("release", Account.LOCKED, Account.EARNED_BACK, "earned back"),
    QuestMissed: ("hold", Account.LOCKED, Account.AT_RISK, "missed, on hold"),
    MakeupCompleted: (
        "refund",
        Account.AT_RISK,
        Account.EARNED_BACK,
        "makeup done, earned back",
    ),
    MakeupFailed: ("forfeit", Account.AT_RISK, Account.FORFEITED, "forfeited"),
}


def move_share(db: Session, event: TaskEvent) -> None:
    """One task's share, once per kind of event. No money on it: nothing moves."""
    occurrence = db.get_one(OccurrenceRow, event.occurrence_id)
    if not occurrence.share_cents:
        return
    verb, source, target, said = MOVES[type(event)]
    transfer(
        LedgerRepository(db),
        event.user_id,
        f"{verb}:{occurrence.id}",
        Money(occurrence.share_cents),
        source,
        target,
        Memo(_describe(occurrence, said), occurrence.pledge_id, occurrence.id),
    )


def _describe(occurrence: OccurrenceRow, said: str) -> str:
    day = occurrence.local_date
    return f"{occurrence.quest.title}, {day:%a %b} {day.day}: {said}"
