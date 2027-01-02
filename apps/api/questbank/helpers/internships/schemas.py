from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from questbank.helpers.internships.rules import BadLink, clean_url

Short = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
ApplicationStatus = Literal["applied", "interview", "offer", "rejected"]


def _link(value: str) -> str:
    try:
        return clean_url(value)
    except BadLink:
        raise ValueError("Paste the job posting link") from None


class Checklist(BaseModel):
    resume_tailored: bool = False
    referral_asked: bool = False
    follow_up_on: date | None = None


class ApplicationIn(Checklist):
    company: Short
    role: Short
    url: Annotated[str, Field(max_length=2000), AfterValidator(_link)]


class ApplicationPatch(Checklist):
    """Only what is sent changes. So a date can also be taken away, with null."""

    status: ApplicationStatus = "applied"


class ApplicationOut(Checklist):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company: str
    role: str
    url: str
    applied_on: date
    status: ApplicationStatus


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    about: str
    url: str
    roles: list[str]


class InternshipsView(BaseModel):
    kind: Literal["internships"] = "internships"
    target: int
    count: int
    done: bool  # the task itself, which a deleted line doesn't undo
    applications: list[ApplicationOut]
    sources: list[SourceOut]
