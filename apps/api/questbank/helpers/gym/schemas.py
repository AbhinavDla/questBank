from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Muscle = Literal["chest", "back", "shoulders", "arms", "legs", "core"]
Equipment = Literal["barbell", "dumbbells", "machines", "cables", "bodyweight"]
Weight = Annotated[float, Field(ge=0, le=2000)]  # in the user's own unit
Reps = Annotated[int, Field(ge=1, le=100)]


class WorkoutIn(BaseModel):
    muscles: list[Muscle] = Field(min_length=1, max_length=6)
    # Left out: the app suggests
    exercise_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=20)
    fresh: bool = False  # don't repeat the last workout


class TemplateIn(BaseModel):
    """Saved under a name that exists, it replaces the old one."""

    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
    ]
    muscles: list[Muscle] = Field(min_length=1, max_length=6)
    exercise_ids: list[UUID] = Field(min_length=1, max_length=20)


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    muscles: list[str]
    exercise_ids: list[UUID]


class SetIn(BaseModel):
    # Made by the phone. A set that is sent twice, after bad Wi-Fi, is saved once.
    id: UUID | None = None
    exercise_id: UUID
    weight: Weight
    reps: Reps


class SetPatch(BaseModel):
    weight: Weight
    reps: Reps


class SetOut(BaseModel):
    id: UUID
    weight: float
    reps: int


class SavedSetOut(SetOut):
    new_record: bool


class ExerciseIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    muscle: Muscle
    equipment: Equipment
    # The 11 characters from a YouTube address, never a whole address
    youtube_id: str | None = Field(default=None, pattern=r"^[\w-]{11}$")


class ExerciseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    muscle: str
    equipment: str
    cues: list[str]
    youtube_id: str | None


class TargetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weight: float
    reps: int


class PlannedExercise(ExerciseOut):
    last_on: date | None
    last: list[TargetOut]  # the sets from last time
    target: TargetOut | None
    sets: list[SetOut]  # today's


class GymView(BaseModel):
    kind: Literal["gym"] = "gym"
    unit: str
    muscles: list[str]
    forgiven: list[str]  # missed yesterday, but trained in the last 48 hours
    source: Literal["ask", "saved", "repeat", "fresh"]
    repeats: date | None  # the day this plan comes from
    exercises: list[PlannedExercise]
    templates: list[TemplateOut]


class RecordOut(BaseModel):
    exercise_id: UUID
    name: str
    weight: float
    reps: int
    done_on: date


class ProgressPoint(BaseModel):
    day: date
    sets: list[TargetOut]
    estimated_max: float


class WorkoutOut(BaseModel):
    occurrence_id: UUID
    done_on: date
    muscles: list[str]
    exercises: list[str]
    total_sets: int


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)


class AnswerOut(BaseModel):
    answer: str
