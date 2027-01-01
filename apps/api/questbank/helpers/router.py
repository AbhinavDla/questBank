from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from questbank.helpers.claude import MaybeClaude
from questbank.helpers.cooking.router import Cooking
from questbank.helpers.cooking.service import CookingView
from questbank.helpers.general import GeneralHelper, GeneralView
from questbank.helpers.gym.router import Gym
from questbank.helpers.gym.schemas import GymView
from questbank.helpers.internships.router import Internships
from questbank.helpers.internships.schemas import InternshipsView
from questbank.helpers.registry import HelperRegistry
from questbank.identity.dependencies import CurrentUser
from questbank.quests.router import Db, Service
from questbank.quests.task_types import TaskType

router = APIRouter(tags=["helpers"])

# `kind` says which one it is, so the web app gets a type for each
HelperView = Annotated[
    GymView | InternshipsView | CookingView | GeneralView, Field(discriminator="kind")
]


def get_general(db: Db, claude: MaybeClaude) -> GeneralHelper:
    return GeneralHelper(db, claude)


General = Annotated[GeneralHelper, Depends(get_general)]


def get_helpers(
    gym: Gym, internships: Internships, cooking: Cooking, general: General
) -> HelperRegistry:
    registry = HelperRegistry(fallback=general)
    registry.register(TaskType.GYM, gym)
    registry.register(TaskType.INTERNSHIPS, internships)
    registry.register(TaskType.COOKING, cooking)
    return registry


@router.get("/occurrences/{occurrence_id}/helper", response_model=HelperView)
def helper(
    occurrence_id: UUID,
    user: CurrentUser,
    quests: Service,
    helpers: Annotated[HelperRegistry, Depends(get_helpers)],
) -> object:
    occurrence = quests.occurrence(user, occurrence_id)
    chosen = helpers.for_type(TaskType(occurrence.quest.task_type))
    return chosen.view(user, occurrence)


@router.post("/occurrences/{occurrence_id}/plan")
def make_plan(
    occurrence_id: UUID, user: CurrentUser, quests: Service, general: General
) -> GeneralView:
    """Call it again for another plan."""
    return general.make_plan(user, quests.occurrence(user, occurrence_id))


class TickIn(BaseModel):
    done: bool


@router.patch("/occurrences/{occurrence_id}/plan/steps/{number}")
def tick_step(
    occurrence_id: UUID,
    number: int,
    body: TickIn,
    user: CurrentUser,
    quests: Service,
    general: General,
) -> GeneralView:
    occurrence = quests.occurrence(user, occurrence_id)
    return general.tick(user, occurrence, number, body.done)
