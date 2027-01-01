"""One door to every helper. A new one is a class and a `register` line."""

from typing import Protocol

from pydantic import BaseModel

from questbank.identity.domain import User
from questbank.quests.models import OccurrenceRow
from questbank.quests.task_types import TaskType


class TaskHelper(Protocol):
    def view(self, user: User, occurrence: OccurrenceRow) -> BaseModel:
        """Facts with a `kind`. Each client decides how to show them."""
        ...


class HelperRegistry:
    def __init__(self, fallback: TaskHelper) -> None:
        self._fallback = fallback
        self._helpers: dict[TaskType, TaskHelper] = {}

    def register(self, task_type: TaskType, helper: TaskHelper) -> None:
        if task_type in self._helpers:
            raise ValueError(f"{task_type} already has a helper")
        self._helpers[task_type] = helper

    def for_type(self, task_type: TaskType) -> TaskHelper:
        return self._helpers.get(task_type, self._fallback)
