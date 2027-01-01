"""Who reacts to what: events inside a transaction, and jobs in the worker."""

from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from questbank.ai import Claude, get_client
from questbank.cache import get_cache
from questbank.events import EventBus
from questbank.identity.service import utc_now
from questbank.jobs.queue import Handler, enqueue
from questbank.jobs.tidy import tidy
from questbank.ledger.closing import close_finished
from questbank.ledger.payouts import MOVES, move_share
from questbank.quests.events import TaskEvent
from questbank.quests.settlement import settle_days
from questbank.quests.stats import forget_stats
from questbank.settings import get_settings
from questbank.verification.leetcode import get_leetcode
from questbank.verification.leetcode_check import check_open_tasks
from questbank.verification.photo import ClaudePhotoJudge, PhotoVerifier
from questbank.verification.photo_check import check_photo, tidy_photos
from questbank.verification.storage import get_storage


def build_bus(db: Session) -> EventBus:
    """One bus per transaction, so listeners are part of it."""
    bus = EventBus()
    for event_type in MOVES:
        bus.subscribe(event_type, lambda event: move_share(db, event))
        bus.subscribe(event_type, lambda event: _forget_stats_soon(db, event))
    return bus


def _forget_stats_soon(db: Session, event: TaskEvent) -> None:
    enqueue(db, "forget_stats", {"user_id": str(event.user_id)})


def settle(sessions: sessionmaker[Session], now: datetime) -> None:
    """The nightly work, in order: days first, then the pledges they belong to."""
    settle_days(sessions, build_bus, now)
    close_finished(sessions, now)


def photo_verifier() -> PhotoVerifier:
    claude = Claude(get_client(), get_settings().photo_model)
    return PhotoVerifier(ClaudePhotoJudge(claude))


def _tidy_all(sessions: sessionmaker[Session]) -> None:
    tidy(sessions, utc_now())
    tidy_photos(sessions, get_storage(), utc_now())


def job_handlers(sessions: sessionmaker[Session]) -> dict[str, Handler]:
    """What the worker can do, by the name of the job."""
    return {
        "forget_stats": lambda db, payload: forget_stats(
            db, get_cache(), UUID(payload["user_id"]), utc_now()
        ),
        "check_leetcode": lambda db, payload: check_open_tasks(
            sessions, get_leetcode(), build_bus, utc_now()
        ),
        "settle": lambda db, payload: settle(sessions, utc_now()),
        "check_photo": lambda db, payload: check_photo(
            sessions,
            get_storage(),
            photo_verifier(),
            build_bus,
            UUID(payload["verification_id"]),
            utc_now(),
        ),
        "tidy": lambda db, payload: _tidy_all(sessions),
    }
