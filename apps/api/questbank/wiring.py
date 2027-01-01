"""Who reacts to what: events inside a transaction, and jobs in the worker."""

from datetime import datetime

from sqlalchemy.orm import Session, sessionmaker

from questbank.events import EventBus
from questbank.identity.service import utc_now
from questbank.jobs.queue import Handler
from questbank.jobs.tidy import tidy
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


def job_handlers(sessions: sessionmaker[Session]) -> dict[str, Handler]:
    """What the worker can do, by the name of the job."""
    return {
        "settle": lambda db, payload: settle(sessions, utc_now()),
        "tidy": lambda db, payload: tidy(sessions, utc_now()),
    }
