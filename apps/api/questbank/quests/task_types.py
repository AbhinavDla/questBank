import re
from dataclasses import dataclass
from enum import StrEnum


class TaskType(StrEnum):
    GYM = "gym"
    INTERNSHIPS = "internships"
    COOKING = "cooking"
    GENERAL = "general"


class VerificationMethod(StrEnum):
    PHOTO = "photo"
    LEETCODE = "leetcode"
    APPLICATION_LOG = "application_log"
    MEAL_PHOTO = "meal_photo"
    TIMER = "timer"
    HONOR = "honor"


MAX_TARGET = 240  # applications a day, or minutes on a timer


@dataclass(frozen=True)
class TaskTypeGuess:
    task_type: TaskType
    verification_method: VerificationMethod
    target_count: int | None = None


# Checked in this order; the first type with a matching word wins.
# \b means "word boundary", so "leg day" matches but "legal" does not.
_KEYWORDS: list[tuple[TaskType, re.Pattern[str]]] = [
    (
        TaskType.GYM,
        re.compile(
            r"\b(gym|workout|lift(ing)?|push day|pull day|leg day|squats?|bench)\b"
        ),
    ),
    (
        TaskType.INTERNSHIPS,
        re.compile(
            r"\binternships?\b|\bappl(y|ications?)\b.*\b(\d+|jobs?|roles?)\b"
            r"|\b(\d+|jobs?) applications?\b"
        ),
    ),
    (
        TaskType.COOKING,
        re.compile(r"\b(cook(ing)?|meal( prep)?|recipe|eat healthy)\b"),
    ),
]

_DEFAULT_METHOD = {
    TaskType.GYM: VerificationMethod.PHOTO,
    TaskType.INTERNSHIPS: VerificationMethod.APPLICATION_LOG,
    TaskType.COOKING: VerificationMethod.MEAL_PHOTO,
}

_COUNT = re.compile(r"\b(\d{1,3})\b")
_DURATION = re.compile(r"\b(\d{1,3})\s*(min|mins|minutes|h|hr|hours?)\b")


def detect_task_type(title: str) -> TaskTypeGuess:
    text = title.strip().lower()

    for task_type, pattern in _KEYWORDS:
        if pattern.search(text):
            target = None
            if task_type is TaskType.INTERNSHIPS and (match := _COUNT.search(text)):
                target = int(match.group(1))
            return TaskTypeGuess(task_type, _DEFAULT_METHOD[task_type], target)

    if "leetcode" in text:
        match = _COUNT.search(text)
        target = int(match.group(1)) if match else 1
        return TaskTypeGuess(TaskType.GENERAL, VerificationMethod.LEETCODE, target)
    # General: suggest a timer when the title names a duration, else honor.
    if match := _DURATION.search(text):
        minutes = int(match[1]) * (60 if match[2].startswith("h") else 1)
        if 1 <= minutes <= MAX_TARGET:
            return TaskTypeGuess(TaskType.GENERAL, VerificationMethod.TIMER, minutes)
    return TaskTypeGuess(TaskType.GENERAL, VerificationMethod.HONOR)
