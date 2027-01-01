import pytest
from pydantic import BaseModel

from questbank.helpers.general import GeneralHelper
from questbank.helpers.gym.rules import (
    SetDone,
    Target,
    estimated_one_rep_max,
    from_kg,
    merge_makeup,
    muscles_in,
    next_target,
    pick,
    to_kg,
)
from questbank.helpers.registry import HelperRegistry
from questbank.identity.domain import User
from questbank.quests.models import OccurrenceRow
from questbank.quests.task_types import TaskType


class Fake:
    def view(self, user: User, occurrence: OccurrenceRow) -> BaseModel:
        raise NotImplementedError


def test_unknown_types_fall_back_to_the_general_helper() -> None:
    general, gym = GeneralHelper(), Fake()
    registry = HelperRegistry(fallback=general)
    registry.register(TaskType.GYM, gym)
    assert registry.for_type(TaskType.GYM) is gym
    assert registry.for_type(TaskType.COOKING) is general
    with pytest.raises(ValueError):
        registry.register(TaskType.GYM, gym)


@pytest.mark.parametrize(
    ("reps", "expected"),
    [
        ([12, 12, 12], Target(8, 75)),
        ([12, 10, 8], Target(9, 70)),
        ([12, 12, 11], Target(12, 70)),
    ],
)
def test_double_progression(reps: list[int], expected: Target) -> None:
    assert next_target([SetDone(r, 70) for r in reps]) == expected


def test_epley() -> None:
    assert estimated_one_rep_max(100, 1) == 100
    assert estimated_one_rep_max(100, 6) == 120


@pytest.mark.parametrize("pounds", [2.5, 45, 70, 132.5, 315])
def test_pounds_survive_the_trip_through_kilograms(pounds: float) -> None:
    assert from_kg(to_kg(pounds, "lb"), "lb") == pounds


@pytest.mark.parametrize(
    ("text", "muscles"),
    [
        ("Arms", ("arms",)),
        ("Chest + back", ("chest", "back")),
        ("push day", ("chest", "shoulders")),
        ("Gym", ()),
        ("legal pushover", ()),  # whole words only
    ],
)
def test_reading_the_split(text: str, muscles: tuple[str, ...]) -> None:
    assert muscles_in(text) == muscles


CHOICES = {
    "arms": ["curl", "pushdown", "hammer curl"],
    "chest": ["bench", "incline press", "fly"],
    "back": ["row", "pull-up", "face pull"],
}


def test_different_splits_combine_and_drop_the_small_ones() -> None:
    day = merge_makeup(["chest", "back"], ["arms"], set())
    assert day.muscles == ("arms", "chest", "back")
    exercises = pick(day.muscles, CHOICES)
    assert len(exercises) == 8
    assert "face pull" not in exercises  # the ninth


def test_same_split_is_not_doubled() -> None:
    assert merge_makeup(["arms"], ["arms"], set()).muscles == ("arms",)


def test_a_muscle_trained_in_the_last_48_hours_is_forgiven() -> None:
    day = merge_makeup(["chest"], ["arms"], {"chest"})
    assert (day.muscles, day.forgiven) == (("arms",), ("chest",))
