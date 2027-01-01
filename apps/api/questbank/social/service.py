"""Groups of friends. Strangers get 404, and members 403 for the owner's buttons."""

from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from questbank.cache import Cache, cached
from questbank.errors import Conflict, Forbidden, NotFound
from questbank.helpers.gym.rules import from_kg
from questbank.identity.domain import User
from questbank.identity.models import UserRow
from questbank.quests.domain import local_day
from questbank.quests.stats import week_start
from questbank.social.models import GroupRow, MembershipRow, new_code
from questbank.social.schemas import (
    FeedLineOut,
    GroupDetailOut,
    LiftOut,
    LiftsOut,
    MemberOut,
    PlaceOut,
    Sharing,
)

MOST_MEMBERS = 20
BOARD_SECONDS = 60
LIFTS = ["Bench press", "Back squat", "Romanian deadlift", "Barbell curl"]
_HERE = Path(__file__).parent
LEADERBOARD, BEST_LIFTS, FEED = (
    text((_HERE / f"{name}.sql").read_text())
    for name in ("leaderboard", "lifts", "feed")
)


class InviteExpired(NotFound):
    code = "invite_expired"
    message = "This invite has expired. Ask for a new one"


class GroupFull(Conflict):
    code = "group_full"
    message = "This group is full"


class NotTheOwner(Forbidden):
    code = "not_the_owner"
    message = "Only the group's owner can do that"


class GroupService:
    def __init__(self, db: Session, cache: Cache, now: Callable[[], datetime]) -> None:
        self._db = db
        self._cache = cache
        self._now = now

    # --- Coming and going ---

    def create(self, user: User, name: str) -> GroupDetailOut:
        group = GroupRow(name=name, owner_id=user.id)
        self._db.add(group)
        self._db.flush()  # the group first, because the membership points to it
        self._db.add(MembershipRow(group_id=group.id, user_id=user.id))
        self._db.commit()
        return self.detail(user, group.id)

    def mine(self, user: User) -> Sequence[GroupRow]:
        return self._db.scalars(
            select(GroupRow)
            .join(MembershipRow, MembershipRow.group_id == GroupRow.id)
            .where(MembershipRow.user_id == user.id)
            .order_by(GroupRow.name, GroupRow.id)
        ).all()

    def join(self, user: User, code: str) -> GroupDetailOut:
        # The lock makes two people wait who both want the last place
        group = self._db.scalar(
            select(GroupRow).where(GroupRow.invite_code == code).with_for_update()
        )
        if group is None:
            raise InviteExpired()
        if self._db.get(MembershipRow, (group.id, user.id)) is None:
            members = MembershipRow.group_id == group.id
            count = select(func.count()).select_from(MembershipRow).where(members)
            if (self._db.scalar(count) or 0) >= MOST_MEMBERS:
                raise GroupFull()
            self._db.add(MembershipRow(group_id=group.id, user_id=user.id))
        self._db.commit()
        return self.detail(user, group.id)

    def remove(self, user: User, group_id: UUID, member_id: UUID) -> None:
        """Leave, or as the owner, send somebody away."""
        group = self._group(user, group_id)
        if member_id != user.id:
            self._must_own(user, group)
        member = self._db.get(MembershipRow, (group_id, member_id))
        if member is None:
            raise NotFound()
        self._take_out(group, member)
        self._db.commit()
        self._forget_board(user, group_id)

    def leave_all(self, user: User) -> None:
        """For somebody who deletes their account. No commit: it's one step of many."""
        mine = select(MembershipRow).where(MembershipRow.user_id == user.id)
        for member in self._db.scalars(mine).all():
            self._take_out(self._db.get_one(GroupRow, member.group_id), member)
            self._forget_board(user, member.group_id)

    def _take_out(self, group: GroupRow, member: MembershipRow) -> None:
        self._db.delete(member)
        self._db.flush()
        if member.user_id == group.owner_id:
            oldest = self._db.scalar(
                select(MembershipRow.user_id)
                .where(MembershipRow.group_id == group.id)
                .order_by(MembershipRow.joined_at)
                .limit(1)
            )
            if oldest:
                group.owner_id = oldest
            else:
                self._db.delete(group)  # the last one turns off the light

    def delete(self, user: User, group_id: UUID) -> None:
        group = self._group(user, group_id)
        self._must_own(user, group)
        self._db.delete(group)
        self._db.commit()

    def reset_invite(self, user: User, group_id: UUID) -> GroupDetailOut:
        group = self._group(user, group_id)
        self._must_own(user, group)
        group.invite_code = new_code()
        self._db.commit()
        return self.detail(user, group_id)

    def share(self, user: User, group_id: UUID, choice: Sharing) -> GroupDetailOut:
        me = self._membership(user, group_id)
        for name, value in choice.model_dump().items():
            setattr(me, name, value)
        self._db.commit()
        # For privacy, even one more minute is too long
        self._forget_board(user, group_id)
        return self.detail(user, group_id)

    # --- Looking ---

    def detail(self, user: User, group_id: UUID) -> GroupDetailOut:
        group = self._group(user, group_id)
        people = self._db.execute(
            select(UserRow.id, UserRow.display_name)
            .join(MembershipRow, MembershipRow.user_id == UserRow.id)
            .where(MembershipRow.group_id == group_id)
            .order_by(MembershipRow.joined_at)
        )
        return GroupDetailOut(
            id=group.id,
            name=group.name,
            invite_code=group.invite_code,
            is_mine=group.owner_id == user.id,
            me=Sharing.model_validate(self._membership(user, group_id)),
            members=[
                MemberOut(
                    user_id=user_id,
                    display_name=name,
                    is_owner=user_id == group.owner_id,
                )
                for user_id, name in people
            ],
        )

    def leaderboard(self, user: User, group_id: UUID) -> list[PlaceOut]:
        """The same for every member, so they can share one answer for a minute."""
        self._membership(user, group_id)  # before the cache: it can't say no
        monday = week_start(local_day(self._now(), user.timezone), 1)

        def load() -> list[dict[str, Any]]:
            week = {"monday": monday, "sunday": monday + timedelta(days=6)}
            rows = self._db.execute(LEADERBOARD, {"group_id": group_id, **week})
            return [
                PlaceOut.model_validate(dict(row)).model_dump(mode="json")
                for row in rows.mappings()
            ]

        key = _board_key(group_id, monday)
        places = cached(self._cache, key, BOARD_SECONDS, load)
        return [PlaceOut.model_validate(place) for place in places]

    def lifts(self, user: User, group_id: UUID) -> LiftsOut:
        self._membership(user, group_id)
        rows = self._db.execute(BEST_LIFTS, {"group_id": group_id, "names": LIFTS})
        private = self._db.scalars(
            select(UserRow.display_name)
            .join(MembershipRow, MembershipRow.user_id == UserRow.id)
            .where(
                MembershipRow.group_id == group_id, MembershipRow.share_lifts.is_(False)
            )
            .order_by(UserRow.display_name)
        ).all()
        return LiftsOut(
            unit=user.units,
            private=list(private),
            lifts=[
                LiftOut(
                    exercise=row.exercise,
                    display_name=row.display_name,
                    weight=from_kg(float(row.weight_kg), user.units),
                    reps=row.reps,
                )
                for row in rows
            ],
        )

    def feed(self, user: User, group_id: UUID) -> list[FeedLineOut]:
        self._membership(user, group_id)
        rows = self._db.execute(FEED, {"group_id": group_id})
        return [FeedLineOut.model_validate(dict(row)) for row in rows.mappings()]

    # --- Small things ---

    def _membership(self, user: User, group_id: UUID) -> MembershipRow:
        row = self._db.get(MembershipRow, (group_id, user.id))
        if row is None:
            raise NotFound()  # no such group, or not yours: a stranger can't tell
        return row

    def _group(self, user: User, group_id: UUID) -> GroupRow:
        self._membership(user, group_id)
        return self._db.get_one(GroupRow, group_id)

    def _must_own(self, user: User, group: GroupRow) -> None:
        if group.owner_id != user.id:
            raise NotTheOwner()

    def _forget_board(self, user: User, group_id: UUID) -> None:
        # Members can be a day apart around midnight, so this week and its neighbors
        today = local_day(self._now(), user.timezone)
        for days in (-1, 0, 1):
            monday = week_start(today + timedelta(days=days), 1)
            self._cache.delete(_board_key(group_id, monday))


def _board_key(group_id: UUID, monday: object) -> str:
    return f"board:{group_id}:{monday}"
