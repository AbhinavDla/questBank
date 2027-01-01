from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import Field

from questbank.helpers.general import GeneralHelper, GeneralView
from questbank.helpers.gym.router import Gym
from questbank.helpers.gym.schemas import GymView
from questbank.helpers.registry import HelperRegistry
from questbank.identity.dependencies import CurrentUser
from questbank.quests.router import Service
from questbank.quests.task_types import TaskType

router = APIRouter(tags=["helpers"])

# `kind` says which one it is, so the web app gets a type for each
HelperView = Annotated[GymView | GeneralView, Field(discriminator="kind")]


def get_helpers(gym: Gym) -> HelperRegistry:
    registry = HelperRegistry(fallback=GeneralHelper())
    registry.register(TaskType.GYM, gym)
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
