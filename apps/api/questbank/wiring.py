"""Who reacts to what: events inside a transaction, and jobs in the worker."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from questbank.ai import Claude, get_client
from questbank.cache import get_cache
from questbank.events import EventBus
from questbank.google.client import get_google
from questbank.google.service import revoke_google
from questbank.helpers.gym.service import GymHelper
from questbank.identity.links import (
    email_change_link,
    email_changed,
    email_reset_link,
)
from questbank.identity.repository import UserRepository
from questbank.identity.service import utc_now
from questbank.jobs.queue import Handler, enqueue
from questbank.jobs.tidy import tidy
from questbank.ledger.closing import close_finished
from questbank.ledger.payouts import MOVES, move_share
from questbank.mail import get_mailer
from questbank.quests.events import (
    MakeupCompleted,
    QuestCompleted,
    QuestMissed,
    TaskEvent,
)
from questbank.quests.makeups import MakeupStatus
from questbank.quests.models import OccurrenceRow
from questbank.quests.repository import QuestRepository
from questbank.quests.settlement import settle_days
from questbank.quests.stats import forget_stats
from questbank.quests.task_types import TaskType
from questbank.reminders.push import get_push
from questbank.reminders.service import remind, send_push
from questbank.settings import get_settings
from questbank.social.feed import tell_groups, update_feed
from questbank.verification.leetcode import get_leetcode
from questbank.verification.leetcode_check import check_open_tasks
from questbank.verification.photo import ClaudePhotoJudge, PhotoVerifier
from questbank.verification.photo_check import check_photo, delete_photos, tidy_photos
from questbank.verification.storage import get_storage


def build_bus(db: Session) -> EventBus:
    """One bus per transaction, so listeners are part of it."""
    bus = EventBus()
    for event_type in MOVES:
        bus.subscribe(event_type, lambda event: move_share(db, event))
        bus.subscribe(event_type, lambda event: _forget_stats_soon(db, event))
    bus.subscribe(QuestCompleted, lambda event: tell_groups(db, event))
    # After the ledger has put the share on hold, so there's something to give back
    bus.subscribe(QuestMissed, lambda event: forgive_tired_muscles(db, bus, event))
    return bus


def forgive_tired_muscles(db: Session, bus: EventBus, event: QuestMissed) -> None:
    """A makeup for what was trained in the last 48 hours would only do harm."""
    missed = db.get_one(OccurrenceRow, event.occurrence_id)
    user = UserRepository(db).get(event.user_id)
    makeup = QuestRepository(db).makeup_of(missed.id)
    if missed.quest.task_type != TaskType.GYM or user is None or makeup is None:
        return
    if GymHelper(db, utc_now).is_rested(user, missed):
        return
    makeup.status, makeup.resolved_at = MakeupStatus.FORGIVEN, utc_now()
    db.flush()
    bus.publish(MakeupCompleted(event.user_id, missed.id))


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
        "feed": lambda db, payload: update_feed(
            db, UUID(payload["user_id"]), date.fromisoformat(payload["day"])
        ),
        "check_leetcode": lambda db, payload: check_open_tasks(
            sessions, get_leetcode(), build_bus, utc_now()
        ),
        "email_reset_link": lambda db, payload: email_reset_link(
            db, get_mailer(), get_settings().web_url, payload["user_id"], utc_now()
        ),
        "email_change_link": lambda db, payload: email_change_link(
            db,
            get_mailer(),
            get_settings().web_url,
            payload["user_id"],
            payload["new_email"],
            utc_now(),
        ),
        "email_changed": lambda db, payload: email_changed(
            get_mailer(), payload["old_email"]
        ),
        "revoke_google": lambda db, payload: revoke_google(
            get_google(), payload["locked"]
        ),
        "remind": lambda db, payload: remind(sessions, utc_now()),
        "push": lambda db, payload: send_push(
            db, get_push(), UUID(payload["device_id"]), payload["body"]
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
        "delete_photos": lambda db, payload: delete_photos(
            get_storage(), payload["keys"]
        ),
        "tidy": lambda db, payload: _tidy_all(sessions),
    }
