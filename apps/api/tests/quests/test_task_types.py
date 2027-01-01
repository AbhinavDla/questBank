import pytest

from questbank.quests.task_types import (
    TaskType,
    VerificationMethod,
    detect_task_type,
)


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("push day", TaskType.GYM),
        ("Leg Day", TaskType.GYM),
        ("apply to 10 internships", TaskType.INTERNSHIPS),
        ("eat healthy / cook at home", TaskType.COOKING),
        ("practice guitar 30 min", TaskType.GENERAL),
        ("call grandma", TaskType.GENERAL),
        ("no phone after 11 pm", TaskType.GENERAL),
        ("read about legal history", TaskType.GENERAL),  # "legal" is not "leg"
        ("apply sunscreen", TaskType.GENERAL),
        ("apply for a passport", TaskType.GENERAL),
        ("5 job applications", TaskType.INTERNSHIPS),
        ("", TaskType.GENERAL),
    ],
)
def test_guesses_the_type_from_the_title(title: str, expected: TaskType) -> None:
    assert detect_task_type(title).task_type is expected


def test_gym_defaults_to_photo_check_in() -> None:
    guess = detect_task_type("push day")
    assert guess.verification_method is VerificationMethod.PHOTO


def test_internships_pre_fill_the_target() -> None:
    guess = detect_task_type("apply to 10 internships")
    assert guess.verification_method is VerificationMethod.APPLICATION_LOG
    assert guess.target_count == 10


def test_a_number_in_a_general_title_is_not_a_target() -> None:
    assert detect_task_type("no phone after 11 pm").target_count is None


def test_cooking_defaults_to_meal_photo() -> None:
    guess = detect_task_type("eat healthy / cook at home")
    assert guess.verification_method is VerificationMethod.MEAL_PHOTO


@pytest.mark.parametrize(
    ("title", "method"),
    [
        ("practice guitar 30 min", VerificationMethod.TIMER),
        ("solve 2 leetcode problems", VerificationMethod.LEETCODE),
        ("call grandma", VerificationMethod.HONOR),
        ("no phone after 11 pm", VerificationMethod.HONOR),
    ],
)
def test_general_always_suggests_a_method(
    title: str, method: VerificationMethod
) -> None:
    assert detect_task_type(title).verification_method is method
