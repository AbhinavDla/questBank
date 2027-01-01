"""How good is the photo check? Two numbers, and the names of the failures."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    name: str
    should_accept: bool
    accepted: bool


@dataclass(frozen=True)
class Report:
    precision: float  # of the photos we accepted, how many were honest?
    recall: float  # of the honest photos, how many did we accept?
    cheats_accepted: tuple[str, ...]
    honest_rejected: tuple[str, ...]


def score(cases: Sequence[Case]) -> Report:
    good = [c for c in cases if c.should_accept and c.accepted]
    cheats = tuple(c.name for c in cases if not c.should_accept and c.accepted)
    refused = tuple(c.name for c in cases if c.should_accept and not c.accepted)
    accepted, honest = len(good) + len(cheats), len(good) + len(refused)
    return Report(
        precision=len(good) / accepted if accepted else 1.0,
        recall=len(good) / honest if honest else 1.0,
        cheats_accepted=cheats,
        honest_rejected=refused,
    )
