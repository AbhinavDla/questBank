"""Makeup rules in plain Python: what you owe the day after a miss."""

from collections.abc import Sequence
from enum import StrEnum

from questbank.quests.task_types import VerificationMethod

DEFAULT_TARGET = {
    VerificationMethod.TIMER: 25,  # minutes
    VerificationMethod.APPLICATION_LOG: 1,
    VerificationMethod.LEETCODE: 1,
}


class MakeupStatus(StrEnum):
    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"
    FORGIVEN = "forgiven"


def units_needed(method: VerificationMethod, target: int | None) -> int:
    """Minutes or a count. 0 for a task that you simply do once."""
    default = DEFAULT_TARGET.get(method)
    return 0 if default is None else target or default


def covered(needs: Sequence[int], units: int | None) -> int:
    """How many tasks in a row are paid for, today's first, then the makeup.

    `units` is None when the proof isn't a number: then once covers them all.
    """
    if units is None:
        return len(needs)
    done = 0
    for need in needs:
        if units < need:
            break
        units -= need
        done += 1
    return done
