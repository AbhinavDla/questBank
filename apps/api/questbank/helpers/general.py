from typing import Literal

from pydantic import BaseModel

from questbank.identity.domain import User
from questbank.quests.models import OccurrenceRow


class GeneralView(BaseModel):
    kind: Literal["general"] = "general"
    tips: list[str]


class GeneralHelper:
    """For everything without a helper of its own, and never an error."""

    def view(self, user: User, occurrence: OccurrenceRow) -> GeneralView:
        return GeneralView(
            tips=[
                "Decide where and when you'll do it today.",
                "Make the first step so small that it takes two minutes.",
                "Put what you need in sight now.",
            ]
        )
