"""Hears about finished tasks, and tells the groups. Quests don't know about it."""

from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from questbank.jobs.queue import enqueue
from questbank.quests.events import TaskEvent
from questbank.quests.models import OccurrenceRow, QuestRow
from questbank.social.models import FeedRow, MembershipRow


def tell_groups(db: Session, event: TaskEvent) -> None:
    shares = MembershipRow.share_completion
    mine = select(MembershipRow).where(MembershipRow.user_id == event.user_id, shares)
    if db.scalars(mine.limit(1)).first():
        day = db.get_one(OccurrenceRow, event.occurrence_id).local_date
        enqueue(db, "feed", {"user_id": str(event.user_id), "day": day.isoformat()})


def update_feed(db: Session, user_id: UUID, day: date) -> None:
    """Counts again and sets the result. Adding 1 would be wrong the second time
    a job runs, and every job can run twice."""
    done, due = db.execute(
        select(func.count().filter(OccurrenceRow.status == "completed"), func.count())
        .select_from(OccurrenceRow)
        .join(OccurrenceRow.quest)
        .where(
            QuestRow.user_id == user_id,
            OccurrenceRow.local_date == day,
            OccurrenceRow.status.in_(("completed", "pending", "missed")),
        )
    ).one()
    groups = db.scalars(
        select(MembershipRow.group_id)
        .where(MembershipRow.user_id == user_id, MembershipRow.share_completion)
        .order_by(MembershipRow.group_id)
    ).all()
    for group_id in groups:
        line = insert(FeedRow).values(
            group_id=group_id, user_id=user_id, local_date=day, done=done, due=due
        )
        db.execute(
            line.on_conflict_do_update(
                index_elements=["group_id", "user_id", "local_date"],
                set_={"done": line.excluded.done, "due": line.excluded.due},
            )
        )
