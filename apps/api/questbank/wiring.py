"""Every listener in one place: who reacts to what."""

from sqlalchemy.orm import Session

from questbank.events import EventBus
from questbank.ledger.payouts import release_share
from questbank.quests.check_in import QuestCompleted


def build_bus(db: Session) -> EventBus:
    """One bus per request, so listeners share the request's transaction."""
    bus = EventBus()
    bus.subscribe(QuestCompleted, lambda event: release_share(db, event))
    return bus
