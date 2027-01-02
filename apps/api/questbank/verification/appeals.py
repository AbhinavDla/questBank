"""Claude can be wrong about a picture. A distance can't."""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import DateTime, ForeignKey, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from questbank.db import Base
from questbank.errors import Conflict
from questbank.events import BusFactory
from questbank.identity.domain import User
from questbank.identity.repository import lock_user
from questbank.ownership import owned_or_404
from questbank.quests.check_in import CheckInService
from questbank.quests.models import OccurrenceRow, QuestRow
from questbank.quests.task_types import VerificationMethod
from questbank.verification.domain import Status, verifiers
from questbank.verification.models import VerificationRow

PER_MONTH = 3


class CannotAppeal(Conflict):
    code = "cannot_appeal"
    message = "You can appeal only when the photo check said no"


class NoAppealsLeft(Conflict):
    code = "no_appeals_left"
    message = "No appeals left until the 1st"


class AppealRow(Base):
    """Kept for the eval set too: each one is a case that Claude got wrong."""

    __tablename__ = "appeals"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    verification_id: Mapped[UUID] = mapped_column(
        ForeignKey("verifications.id", ondelete="CASCADE"), unique=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


def appeal(
    db: Session,
    user: User,
    verification_id: UUID,
    build_bus: BusFactory,
    now: Callable[[], datetime],
) -> int:
    """Accept the photo after all. Returns how many appeals are left."""
    lock_user(db, user.id)
    row = db.get(VerificationRow, verification_id, populate_existing=True)
    occurrence = db.get_one(OccurrenceRow, row.occurrence_id) if row else None
    owned_or_404(occurrence.quest if occurrence else None, user.id)
    assert row is not None
    if not row.can_appeal:
        raise CannotAppeal()
    left = appeals_left(db, user, now())
    if left <= 0:
        raise NoAppealsLeft()

    db.add(AppealRow(verification_id=row.id, created_at=now()))
    row.status, row.can_appeal = Status.ACCEPTED, False
    row.reasons = [*row.reasons, "Appealed"]
    sent_at = row.created_at  # it counts for the day it was sent
    check_in = CheckInService(db, verifiers, build_bus(db), lambda: sent_at)
    check_in.complete(user, row.occurrence_id, VerificationMethod.PHOTO)
    db.commit()
    return left - 1


def appeals_left(db: Session, user: User, now: datetime) -> int:
    return max(0, PER_MONTH - _used(db, user, now))


def _used(db: Session, user: User, now: datetime) -> int:
    month_start = now.astimezone(ZoneInfo(user.timezone)).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    stmt = (
        select(func.count())
        .select_from(AppealRow)
        .join(VerificationRow, AppealRow.verification_id == VerificationRow.id)
        .join(OccurrenceRow, VerificationRow.occurrence_id == OccurrenceRow.id)
        .join(QuestRow, OccurrenceRow.quest_id == QuestRow.id)
        .where(QuestRow.user_id == user.id, AppealRow.created_at >= month_start)
    )
    return db.scalar(stmt) or 0
