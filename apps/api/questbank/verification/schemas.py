from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CalibrationOut(BaseModel):
    calibrated_at: datetime | None  # None: not done yet
    next_from: datetime | None = None  # a new place is waiting for its day to pass


class ChallengeIn(BaseModel):
    occurrence_id: UUID


class ChallengeOut(BaseModel):
    id: UUID
    code: str
    instruction: str
    expires_in_seconds: int  # a phone's own clock may be wrong


class VerificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    method: str
    status: str
    reasons: list[str]
    created_at: datetime
    has_photo: bool
    can_appeal: bool


class AppealOut(BaseModel):
    left_this_month: int
