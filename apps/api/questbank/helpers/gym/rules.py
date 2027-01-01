"""Gym rules: all plain Python, no AI."""

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

MAX_EXERCISES = 8
MUSCLES = ("chest", "back", "shoulders", "arms", "legs", "core")
KG_PER_LB = 0.45359237

# The words people use, and the muscles they mean
_WORDS = {
    "chest": r"chest|push|upper|bench|full body",
    "back": r"back|pull|upper|full body",
    "shoulders": r"shoulders?|push|upper",
    "arms": r"arms?|biceps?|triceps?",
    "legs": r"legs?|squats?|glutes?|lower|full body",
    "core": r"core|abs",
}


def muscles_in(text: str) -> tuple[str, ...]:
    """ "Chest + back" and "push day" both say what's being trained."""
    return tuple(
        muscle
        for muscle, words in _WORDS.items()
        if re.search(rf"\b({words})\b", text.lower())
    )


def to_kg(weight: float, unit: str) -> float:
    return round(weight * KG_PER_LB if unit == "lb" else weight, 2)


def from_kg(kg: float, unit: str) -> float:
    return round(kg / KG_PER_LB if unit == "lb" else kg, 1)


@dataclass(frozen=True)
class SetDone:
    reps: int
    weight: float


@dataclass(frozen=True)
class Target:
    reps: int
    weight: float


def weight_step(muscle: str, unit: str) -> float:
    big = muscle == "legs"
    if unit == "lb":
        return 10 if big else 5
    return 5 if big else 2.5


def next_target(
    last: Sequence[SetDone], low: int = 8, high: int = 12, step: float = 5
) -> Target:
    """Double progression: add reps until every set is at the top, then weight."""
    if not last:
        raise ValueError("no previous sets")
    weight = max(s.weight for s in last)
    if all(s.reps >= high for s in last):
        return Target(reps=low, weight=weight + step)
    weakest = min(s.reps for s in last)
    return Target(reps=min(weakest + 1, high), weight=weight)


def estimated_one_rep_max(weight: float, reps: int) -> float:
    """Epley: weight x (1 + reps / 30). A single rep is its own max."""
    if reps < 1:
        raise ValueError("reps must be at least 1")
    return weight if reps == 1 else round(weight * (1 + reps / 30), 1)


@dataclass(frozen=True)
class MergedGymDay:
    muscles: tuple[str, ...]
    forgiven: tuple[str, ...]


def merge_makeup(
    missed: Sequence[str], today: Sequence[str], trained_last_48h: Collection[str]
) -> MergedGymDay:
    """Yesterday's missed muscles join today's, but never twice and never tired."""
    forgiven = tuple(m for m in missed if m in trained_last_48h and m not in today)
    owed = [m for m in missed if m not in forgiven and m not in today]
    return MergedGymDay((*today, *owed), forgiven)


def pick[T](muscles: Sequence[str], choices: Mapping[str, Sequence[T]]) -> list[T]:
    """Each muscle's best exercise first, then everyone's second, and so on.

    So when the limit of 8 cuts something, it cuts the small ones.
    """
    each = 4 if len(muscles) < 2 else 3
    rounds = [
        choices[muscle][rank]
        for rank in range(each)
        for muscle in muscles
        if rank < len(choices.get(muscle, ()))
    ]
    return rounds[:MAX_EXERCISES]
