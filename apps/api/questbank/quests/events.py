"""Things that happened to a task. Other modules listen; see wiring.py."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class TaskEvent:
    user_id: UUID
    occurrence_id: UUID  # for a makeup: the day that was missed


class QuestCompleted(TaskEvent):
    pass


class QuestMissed(TaskEvent):
    pass


class MakeupCompleted(TaskEvent):
    pass


class MakeupFailed(TaskEvent):
    pass
