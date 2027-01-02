from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class GroupIn(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
    ]


class JoinIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class Sharing(BaseModel):
    """What one person shows in one group. Nothing is on until they say so."""

    model_config = ConfigDict(from_attributes=True)

    share_completion: bool
    share_titles: bool
    share_lifts: bool


class MemberOut(BaseModel):
    user_id: UUID
    display_name: str
    is_owner: bool


class GroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


class GroupDetailOut(GroupOut):
    invite_code: str
    is_mine: bool
    me: Sharing
    members: list[MemberOut]


class PlaceOut(BaseModel):
    user_id: UUID
    display_name: str
    done: int
    due: int
    percent: int
    streak: int
    place: int


class LiftOut(BaseModel):
    exercise: str
    display_name: str
    weight: float
    reps: int


class LiftsOut(BaseModel):
    unit: str
    lifts: list[LiftOut]
    private: list[str]  # who doesn't show theirs


class FeedLineOut(BaseModel):
    display_name: str
    local_date: date
    done: int
    due: int
    unlocked_early: bool  # a line about a pledge that was given up
    titles: list[str] | None  # None: this person doesn't show them
