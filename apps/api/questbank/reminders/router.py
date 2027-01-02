from datetime import time
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from questbank.cache import get_redis
from questbank.identity.dependencies import CurrentUser
from questbank.quests.router import Db
from questbank.rate_limit import RateLimiter
from questbank.reminders.models import PushDeviceRow
from questbank.reminders.push import check_endpoint, public_key
from questbank.reminders.service import notify

router = APIRouter(tags=["reminders"])
Key = Annotated[str, Field(pattern=r"^[\w-]{10,200}$")]


class RemindersOut(BaseModel):
    public_key: str | None  # None: this server can't send any
    devices: int
    remind_at: time


class DeviceIn(BaseModel):
    endpoint: str = Field(max_length=1000)
    p256dh: Key
    auth: Key


class DeviceGoneIn(BaseModel):
    endpoint: str = Field(max_length=1000)


@lru_cache
def test_limit() -> RateLimiter:
    return RateLimiter(get_redis(), "test-push", limit=5, window_seconds=3600)


@router.get("/me/reminders")
def reminders(user: CurrentUser, db: Db) -> RemindersOut:
    count = select(func.count()).where(PushDeviceRow.user_id == user.id)
    return RemindersOut(
        public_key=public_key(),
        devices=db.scalar(count) or 0,
        remind_at=user.remind_at,
    )


@router.post("/me/reminders/devices", status_code=status.HTTP_204_NO_CONTENT)
def add_device(body: DeviceIn, user: CurrentUser, db: Db) -> None:
    """Whoever is logged in on this browser now gets its reminders."""
    check_endpoint(body.endpoint)
    values = {**body.model_dump(), "user_id": user.id}
    db.execute(
        insert(PushDeviceRow)
        .values(values)
        .on_conflict_do_update(index_elements=["endpoint"], set_=values)
    )
    db.commit()


@router.post("/me/reminders/devices/remove", status_code=status.HTTP_204_NO_CONTENT)
def remove_device(body: DeviceGoneIn, user: CurrentUser, db: Db) -> None:
    db.execute(
        delete(PushDeviceRow).where(
            PushDeviceRow.endpoint == body.endpoint, PushDeviceRow.user_id == user.id
        )
    )
    db.commit()


@router.post("/me/reminders/test", status_code=status.HTTP_202_ACCEPTED)
def test_reminder(
    user: CurrentUser,
    db: Db,
    limit: Annotated[RateLimiter, Depends(test_limit)],
) -> None:
    limit.enforce(str(user.id))
    notify(db, user.id, "This is how a reminder looks.")
    db.commit()
