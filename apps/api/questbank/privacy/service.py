from collections.abc import Callable
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from questbank.db import Base
from questbank.errors import Conflict
from questbank.google.models import GoogleAccountRow
from questbank.identity.domain import User
from questbank.identity.models import UserRow
from questbank.identity.repository import lock_user
from questbank.jobs.queue import enqueue
from questbank.ledger.service import has_active_pledge
from questbank.privacy.rules import RULES, TABLES, Erase
from questbank.quests.domain import local_day
from questbank.quests.models import QuestRow
from questbank.quests.repository import QuestRepository
from questbank.social.service import GroupService
from questbank.verification.models import CalibrationRow, VerificationRow


class PledgeStillRunning(Conflict):
    code = "active_pledge"
    message = "Finish or unlock your pledge first. Then you can delete your account"


class PrivacyService:
    def __init__(
        self, db: Session, groups: GroupService, now: Callable[[], datetime]
    ) -> None:
        self._db = db
        self._groups = groups
        self._now = now

    def export(self, user_id: UUID) -> dict[str, list[dict[str, Any]]]:
        """Every row about one person, by table. Without secrets such as hashes."""
        found = {}
        for name, rule in RULES.items():
            columns = [c for c in TABLES[name].c if c.name not in rule.secret]
            rows = self._db.execute(select(*columns).where(rule.mine(user_id)))
            found[name] = [dict(row) for row in rows.mappings()]
        return found

    def erase(self, user: User) -> None:
        """Remove the person, keep the books. All of it, or nothing."""
        lock_user(self._db, user.id)
        if has_active_pledge(self._db, user.id):
            raise PledgeStillRunning()  # or this would be the free way out
        self._delete_photos_soon(user.id)
        self._close_google_soon(user.id)
        self._groups.leave_all(user)
        self._stop_quests(user)
        # Backwards: a table comes before the tables it points to
        for table in reversed(Base.metadata.sorted_tables):
            rule = RULES.get(table.name)
            if rule is None or rule.erase is Erase.KEEP:
                continue
            mine = rule.mine(user.id)
            if isinstance(rule.erase, dict):
                self._db.execute(update(table).where(mine).values(rule.erase))
            else:
                self._db.execute(delete(table).where(mine))
        self._become_nobody(user.id)
        enqueue(self._db, "forget_stats", {"user_id": str(user.id)})
        self._db.commit()

    def _delete_photos_soon(self, user_id: UUID) -> None:
        """Files aren't part of the transaction, so a job deletes them after it."""
        keys = [
            key
            for row in (VerificationRow, CalibrationRow)
            for key in self._db.scalars(
                select(row.photo_key).where(
                    RULES[row.__tablename__].mine(user_id), row.photo_key.is_not(None)
                )
            )
        ]
        if avatar := self._db.get_one(UserRow, user_id).avatar_key:
            keys.append(avatar)
        if keys:
            enqueue(self._db, "delete_photos", {"keys": keys})

    def _close_google_soon(self, user_id: UUID) -> None:
        """Google would keep our permission. So a job hands it back."""
        row = self._db.get(GoogleAccountRow, user_id)
        if row and row.calendar_token:
            enqueue(self._db, "revoke_google", {"locked": row.calendar_token})

    def _stop_quests(self, user: User) -> None:
        """No new days, and nothing left open."""
        today = local_day(self._now(), user.timezone)
        repository = QuestRepository(self._db)
        for quest in self._db.scalars(
            select(QuestRow).where(QuestRow.user_id == user.id)
        ):
            quest.archived_at = quest.archived_at or self._now()
            repository.remove_pending_from(quest.id, today)

    def _become_nobody(self, user_id: UUID) -> None:
        row = self._db.get_one(UserRow, user_id)
        row.email = f"deleted-{uuid4()}@invalid"  # the real one is free again
        row.password_hash = None  # nobody can log in
        row.email_verified_at = None
        row.display_name = "Deleted user"
        row.avatar_key = None
        row.leetcode_username = ""
        row.timezone = "UTC"
        row.equipment, row.diet_prefs = [], []
