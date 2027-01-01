from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from questbank.cache import CacheDep, get_redis
from questbank.identity.dependencies import CurrentUser
from questbank.identity.service import utc_now
from questbank.quests.router import Db
from questbank.rate_limit import RateLimiter
from questbank.social.schemas import (
    FeedLineOut,
    GroupDetailOut,
    GroupIn,
    GroupOut,
    JoinIn,
    LiftsOut,
    PlaceOut,
    Sharing,
)
from questbank.social.service import GroupService

router = APIRouter(prefix="/groups", tags=["groups"])


def get_groups(db: Db, cache: CacheDep) -> GroupService:
    return GroupService(db, cache, utc_now)


Groups = Annotated[GroupService, Depends(get_groups)]


@lru_cache
def join_limit() -> RateLimiter:
    """An invite code is a small password, so nobody gets to try many."""
    return RateLimiter(get_redis(), "join", limit=20, window_seconds=3600)


@router.get("")
def my_groups(user: CurrentUser, groups: Groups) -> list[GroupOut]:
    return [GroupOut.model_validate(row) for row in groups.mine(user)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_group(body: GroupIn, user: CurrentUser, groups: Groups) -> GroupDetailOut:
    return groups.create(user, body.name)


@router.post("/join")
def join_group(
    body: JoinIn,
    user: CurrentUser,
    groups: Groups,
    limit: Annotated[RateLimiter, Depends(join_limit)],
) -> GroupDetailOut:
    limit.enforce(str(user.id))
    return groups.join(user, body.code)


@router.get("/{group_id}")
def get_group(group_id: UUID, user: CurrentUser, groups: Groups) -> GroupDetailOut:
    return groups.detail(user, group_id)


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_group(group_id: UUID, user: CurrentUser, groups: Groups) -> None:
    groups.delete(user, group_id)


@router.put("/{group_id}/me")
def set_sharing(
    group_id: UUID, body: Sharing, user: CurrentUser, groups: Groups
) -> GroupDetailOut:
    return groups.share(user, group_id, body)


@router.delete(
    "/{group_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT
)
def remove_member(
    group_id: UUID, member_id: UUID, user: CurrentUser, groups: Groups
) -> None:
    """With your own ID: leave the group."""
    groups.remove(user, group_id, member_id)


@router.post("/{group_id}/invite")
def reset_invite(group_id: UUID, user: CurrentUser, groups: Groups) -> GroupDetailOut:
    """A new code. The old link stops working."""
    return groups.reset_invite(user, group_id)


@router.get("/{group_id}/leaderboard")
def leaderboard(group_id: UUID, user: CurrentUser, groups: Groups) -> list[PlaceOut]:
    return groups.leaderboard(user, group_id)


@router.get("/{group_id}/lifts")
def best_lifts(group_id: UUID, user: CurrentUser, groups: Groups) -> LiftsOut:
    return groups.lifts(user, group_id)


@router.get("/{group_id}/feed")
def feed(group_id: UUID, user: CurrentUser, groups: Groups) -> list[FeedLineOut]:
    return groups.feed(user, group_id)
