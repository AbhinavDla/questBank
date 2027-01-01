from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.identity.dependencies import CurrentUser
from questbank.identity.service import utc_now
from questbank.screen_time.rules import LIMITED, NEVER_LIMITED
from questbank.screen_time.service import ScreenTimeService

router = APIRouter(tags=["screen time"])


class PolicyOut(BaseModel):
    """Made for a phone app that could enforce it one day. For now, you do."""

    local_date: date
    limit_minutes: int | None  # null: unlimited
    reason: str
    categories: tuple[str, ...] = LIMITED
    never_limited: tuple[str, ...] = NEVER_LIMITED
    lifts_when: str = "all of today's tasks and yesterday's makeups are done"
    lifted_at: datetime | None
    set_confirmed_at: datetime | None
    applies: bool


class LimitDayOut(BaseModel):
    day: date
    limit_minutes: int | None


def get_screen_time(db: Annotated[Session, Depends(get_session)]) -> ScreenTimeService:
    return ScreenTimeService(db, utc_now)


ScreenTime = Annotated[ScreenTimeService, Depends(get_screen_time)]


@router.get("/me/screen-time-policy")
def policy(user: CurrentUser, screen_time: ScreenTime) -> PolicyOut | None:
    found = screen_time.policy(user)
    if found is None:
        return None
    return PolicyOut(
        local_date=found.local_date,
        limit_minutes=found.limit_minutes,
        reason=f"Yesterday was {found.yesterday_percent}% done",
        lifted_at=found.lifted_at,
        set_confirmed_at=found.set_confirmed_at,
        applies=found.applies,
    )


@router.post(
    "/me/screen-time-policy/confirmations", status_code=status.HTTP_204_NO_CONTENT
)
def confirm(user: CurrentUser, screen_time: ScreenTime) -> None:
    """ "I set it on my phone." """
    screen_time.confirm(user)


@router.get("/me/screen-time-days")
def history(user: CurrentUser, screen_time: ScreenTime) -> list[LimitDayOut]:
    return [
        LimitDayOut(day=day, limit_minutes=limit)
        for day, limit in screen_time.history(user)
    ]
