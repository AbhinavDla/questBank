"""The top of the profile: your photo, and what is left of each way out."""

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.errors import NotFound
from questbank.identity.dependencies import CurrentUser, Service
from questbank.identity.domain import User
from questbank.identity.schemas import UserOut
from questbank.identity.service import utc_now
from questbank.jobs.queue import enqueue
from questbank.ledger.freeze import FreezeService
from questbank.ledger.models import PledgeRow
from questbank.ledger.unlock import UnlockRow
from questbank.quests.domain import local_day
from questbank.screen_time.service import ScreenTimeService
from questbank.verification.appeals import appeals_left
from questbank.verification.photo_service import save_photo
from questbank.verification.router import Photo
from questbank.verification.storage import Storage

router = APIRouter(tags=["profile"])
Db = Annotated[Session, Depends(get_session)]


class UnlockedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    starts_on: date
    ends_on: date
    completed_at: datetime


class OverviewOut(BaseModel):
    freezes_left: int
    appeals_left: int
    unlimited_days: int | None  # this month. None: no screen time at stake
    unlocks: list[UnlockedOut]


@router.get("/me/overview")
def overview(user: CurrentUser, db: Db) -> OverviewOut:
    """This month's counts, in the user's own time zone."""
    unlocks = db.execute(
        select(PledgeRow.starts_on, PledgeRow.ends_on, UnlockRow.completed_at)
        .join(UnlockRow, UnlockRow.pledge_id == PledgeRow.id)
        .where(PledgeRow.user_id == user.id, UnlockRow.state == "completed")
        .order_by(UnlockRow.completed_at.desc())
    )
    return OverviewOut(
        freezes_left=FreezeService(db, utc_now).overview(user).left_this_month,
        appeals_left=appeals_left(db, user, utc_now()),
        unlimited_days=_unlimited_days(db, user),
        unlocks=[UnlockedOut.model_validate(row) for row in unlocks],
    )


def _unlimited_days(db: Session, user: User) -> int | None:
    days = ScreenTimeService(db, utc_now).history(user)
    if not days and not user.screen_time_stake_enabled:
        return None
    first = local_day(utc_now(), user.timezone).replace(day=1)
    return sum(limit is None for day, limit in days if day >= first)


@router.put("/me/avatar")
def change_avatar(
    user: CurrentUser, photo: Photo, service: Service, storage: Storage, db: Db
) -> UserOut:
    """Cleaned like every photo here: a real image, smaller, and without its GPS."""
    key = save_photo(storage, "avatars", user.id, photo)
    return _replace(db, service, user, key)


@router.delete("/me/avatar")
def remove_avatar(user: CurrentUser, service: Service, db: Db) -> UserOut:
    return _replace(db, service, user, None)


def _replace(db: Session, service: Service, user: User, key: str | None) -> UserOut:
    if user.avatar_key:
        enqueue(db, "delete_photos", {"keys": [user.avatar_key]})
    changed = service.update_profile(user, {"avatar_key": key})  # commits both
    return UserOut.model_validate(changed, from_attributes=True)


@router.get("/me/avatar", status_code=status.HTTP_307_TEMPORARY_REDIRECT)
def see_avatar(user: CurrentUser, storage: Storage) -> RedirectResponse:
    """To a link that works for five minutes."""
    if user.avatar_key is None:
        raise NotFound()
    return RedirectResponse(storage.link(user.avatar_key))
