"""Verifiers: one interface, one class per method, one factory to pick."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from math import ceil
from typing import Protocol

from questbank.quests.task_types import VerificationMethod


class Status(StrEnum):
    CHECKING = "checking"  # the worker is on it
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    PENDING_REVIEW = "pending_review"


@dataclass(frozen=True)
class Evidence:
    """What one check-in brings. The server measures the seconds, not the phone."""

    sentence: str = ""
    seconds: int | None = None
    count: int | None = None
    needed: int = 0  # minutes, or a count

    @property
    def units(self) -> int | None:
        """A count, or whole minutes. None when the proof isn't a number."""
        return self.count if self.seconds is None else self.seconds // 60


@dataclass(frozen=True)
class VerificationResult:
    status: Status
    reasons: tuple[str, ...] = ()


class Verifier(Protocol):
    def verify(self, evidence: Evidence) -> VerificationResult: ...


class HonorVerifier:
    def verify(self, evidence: Evidence) -> VerificationResult:
        if len(evidence.sentence.strip()) < 10:
            return VerificationResult(Status.REJECTED, ("Write one full sentence",))
        return VerificationResult(Status.ACCEPTED)


class TimerVerifier:
    def verify(self, evidence: Evidence) -> VerificationResult:
        if evidence.seconds is None:
            return VerificationResult(Status.REJECTED, ("Start the timer first",))
        left = evidence.needed * 60 - evidence.seconds
        if left > 0:
            reason = f"{ceil(left / 60)} min to go"
            return VerificationResult(Status.REJECTED, (reason,))
        return VerificationResult(Status.ACCEPTED)


class CountVerifier:
    def verify(self, evidence: Evidence) -> VerificationResult:
        count = evidence.count or 0
        if count < max(1, evidence.needed):
            reason = f"{count} of {evidence.needed} done today"
            return VerificationResult(Status.REJECTED, (reason,))
        return VerificationResult(Status.ACCEPTED)


class NoVerifier(LookupError):
    pass


class VerifierFactory:
    def __init__(self, verifiers: Mapping[VerificationMethod, Verifier]) -> None:
        self._verifiers = dict(verifiers)

    def for_method(self, method: VerificationMethod) -> Verifier:
        try:
            return self._verifiers[method]
        except KeyError:
            raise NoVerifier(f"no verifier for {method}") from None


verifiers = VerifierFactory(
    {
        VerificationMethod.HONOR: HonorVerifier(),
        VerificationMethod.TIMER: TimerVerifier(),
        VerificationMethod.LEETCODE: CountVerifier(),
        VerificationMethod.APPLICATION_LOG: CountVerifier(),
    }
)
