"""Every listener in one place: who reacts to what."""

from datetime import datetime

from sqlalchemy.orm import Session, sessionmaker

from questbank.events import EventBus
from questbank.ledger.closing import close_finished
from questbank.ledger.payouts import MOVES, move_share
from questbank.quests.settlement import settle_days


def build_bus(db: Session) -> EventBus:
    """One bus per transaction, so listeners are part of it."""
    bus = EventBus()
    for event_type in MOVES:
        bus.subscribe(event_type, lambda event: move_share(db, event))
    return bus


def settle(sessions: sessionmaker[Session], now: datetime) -> None:
    """The nightly work, in order: days first, then the pledges they belong to."""
    settle_days(sessions, build_bus, now)
    close_finished(sessions, now)
