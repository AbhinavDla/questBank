from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from questbank.helpers.claude import MaybeClaude
from questbank.helpers.gym.coach import ask_coach
from questbank.helpers.gym.schemas import (
    AnswerOut,
    ExerciseIn,
    ExerciseOut,
    GymView,
    Muscle,
    ProgressPoint,
    QuestionIn,
    RecordOut,
    SavedSetOut,
    SetIn,
    SetOut,
    SetPatch,
    TemplateIn,
    TemplateOut,
    WorkoutIn,
    WorkoutOut,
)
from questbank.helpers.gym.service import GymHelper
from questbank.identity.dependencies import CurrentUser
from questbank.identity.service import utc_now
from questbank.quests.router import Db, Service

router = APIRouter(tags=["gym"])


def get_gym(db: Db) -> GymHelper:
    return GymHelper(db, utc_now)


Gym = Annotated[GymHelper, Depends(get_gym)]


@router.put("/occurrences/{occurrence_id}/workout")
def choose_workout(
    occurrence_id: UUID, body: WorkoutIn, user: CurrentUser, quests: Service, gym: Gym
) -> GymView:
    return gym.choose(user, quests.occurrence(user, occurrence_id), body)


@router.post("/occurrences/{occurrence_id}/sets", status_code=status.HTTP_201_CREATED)
def add_set(
    occurrence_id: UUID, body: SetIn, user: CurrentUser, quests: Service, gym: Gym
) -> SavedSetOut:
    return gym.add_set(user, quests.occurrence(user, occurrence_id), body)


@router.patch("/sets/{set_id}")
def change_set(set_id: UUID, body: SetPatch, user: CurrentUser, gym: Gym) -> SetOut:
    return gym.change_set(user, set_id, body)


@router.delete("/sets/{set_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_set(set_id: UUID, user: CurrentUser, gym: Gym) -> None:
    gym.delete_set(user, set_id)


@router.get("/exercises")
def exercises(
    user: CurrentUser,
    gym: Gym,
    muscle: Muscle | None = None,
    q: Annotated[str, Query(max_length=60)] = "",
) -> list[ExerciseOut]:
    return [ExerciseOut.model_validate(row) for row in gym.search(user, muscle, q)]


@router.post("/exercises", status_code=status.HTTP_201_CREATED)
def create_exercise(body: ExerciseIn, user: CurrentUser, gym: Gym) -> ExerciseOut:
    return ExerciseOut.model_validate(gym.create_exercise(user, body))


@router.get("/exercises/{exercise_id}/history")
def exercise_history(
    exercise_id: UUID, user: CurrentUser, gym: Gym
) -> list[ProgressPoint]:
    return gym.history(user, exercise_id)


@router.post("/me/workout-templates", status_code=status.HTTP_201_CREATED)
def save_template(body: TemplateIn, user: CurrentUser, gym: Gym) -> list[TemplateOut]:
    return gym.save_template(user, body)


@router.delete("/me/workout-templates/{template_id}", status_code=204)
def delete_template(template_id: UUID, user: CurrentUser, gym: Gym) -> None:
    gym.delete_template(user, template_id)


@router.get("/me/records")
def records(user: CurrentUser, gym: Gym) -> list[RecordOut]:
    return gym.records(user)


@router.get("/me/workouts")
def workouts(user: CurrentUser, gym: Gym) -> list[WorkoutOut]:
    return gym.workouts(user)


@router.post("/me/coach")
def coach(
    body: QuestionIn, user: CurrentUser, gym: Gym, claude: MaybeClaude
) -> AnswerOut:
    return AnswerOut(answer=ask_coach(gym, claude, user, body.question))
