from datetime import datetime
from typing import Annotated
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

_TIMEZONES = available_timezones()


def _real_timezone(value: str) -> str:
    if value not in _TIMEZONES:
        raise ValueError("Pick a time zone from the list, like America/Los_Angeles")
    return value


TimeZone = Annotated[str, AfterValidator(_real_timezone)]
DisplayName = Annotated[str, Field(min_length=1, max_length=40)]


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    display_name: DisplayName
    timezone: TimeZone


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class ProfilePatch(BaseModel):
    # forbid: sending "email" (or anything else not listed) is a 422
    model_config = ConfigDict(extra="forbid")

    display_name: DisplayName | None = None
    timezone: TimeZone | None = None


class UserOut(BaseModel):
    id: UUID
    email: str
    display_name: str
    timezone: str
    avatar_url: str | None
    units: str
    week_start: int
    money_stake_enabled: bool
    created_at: datetime
