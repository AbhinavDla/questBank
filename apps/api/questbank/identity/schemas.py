from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from questbank.settings import get_settings

_TIMEZONES = available_timezones()


def _real_timezone(value: str) -> str:
    if value not in _TIMEZONES:
        raise ValueError("Pick a time zone from the list, like America/Los_Angeles")
    return value


TimeZone = Annotated[str, AfterValidator(_real_timezone)]
DisplayName = Annotated[str, Field(min_length=1, max_length=40)]
Equipment = Literal["barbell", "dumbbells", "machines", "cables", "bodyweight"]
Diet = Literal[
    "vegetarian", "vegan", "halal", "kosher", "gluten_free", "dairy_free", "nut_free"
]


Password = Annotated[str, Field(min_length=10, max_length=128)]


class RegisterIn(BaseModel):
    email: EmailStr
    password: Password
    display_name: DisplayName
    timezone: TimeZone
    units: Literal["kg", "lb"] = "kg"


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(max_length=100)
    password: Password


class NewPasswordIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: Password


class NewEmailIn(BaseModel):
    password: str = Field(max_length=128)
    new_email: EmailStr


class TokenIn(BaseModel):
    token: str = Field(max_length=100)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class ProfilePatch(BaseModel):
    # forbid: sending "email" (or anything else not listed) is a 422
    model_config = ConfigDict(extra="forbid")

    display_name: DisplayName | None = None
    timezone: TimeZone | None = None
    units: Literal["kg", "lb"] | None = None
    week_start: Annotated[int, Field(ge=1, le=7)] | None = None
    equipment: list[Equipment] | None = Field(default=None, max_length=5)
    diet_prefs: list[Diet] | None = Field(default=None, max_length=7)
    leetcode_username: str | None = Field(default=None, pattern=r"^[\w-]{0,40}$")
    # Not later: a reminder needs a quarter of an hour before midnight
    remind_at: Annotated[time, Field(ge=time(6), le=time(23, 30))] | None = None
    money_stake_enabled: bool | None = None
    hardcore_mode: bool | None = None
    screen_time_stake_enabled: bool | None = None
    theme_preset: (
        Literal["default", "midnight", "forest", "sunset", "contrast"] | None
    ) = None
    theme_mode: Literal["system", "light", "dark"] | None = None
    density: Literal["comfortable", "compact"] | None = None


class UserOut(BaseModel):
    id: UUID
    email: str
    has_password: bool
    display_name: str
    timezone: str
    avatar_url: str | None
    units: str
    week_start: int
    equipment: list[str]
    diet_prefs: list[str]
    leetcode_username: str
    practice_week_ends_on: date | None
    money_stake_enabled: bool
    hardcore_mode: bool
    screen_time_stake_enabled: bool
    theme_preset: str
    theme_mode: str
    density: str
    ai_enabled: bool = Field(default_factory=lambda: get_settings().ai_enabled)
    created_at: datetime
