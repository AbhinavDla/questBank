from datetime import UTC, datetime, timedelta

import pytest

from questbank.quests.task_types import VerificationMethod
from questbank.verification.domain import (
    Evidence,
    HonorVerifier,
    NoVerifier,
    Status,
    TimerVerifier,
    VerifierFactory,
)

NOON = datetime(2027, 1, 7, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    ("sentence", "status"),
    [
        ("Read 20 pages", Status.ACCEPTED),
        ("done", Status.REJECTED),
        ("          ", Status.REJECTED),  # ten spaces are not a sentence
    ],
)
def test_honor_needs_a_sentence(sentence: str, status: Status) -> None:
    result = HonorVerifier().verify(Evidence(NOON, sentence=sentence))
    assert result.status is status


@pytest.mark.parametrize(
    ("took", "status", "reasons"),
    [
        (timedelta(minutes=30), Status.ACCEPTED, ()),
        (timedelta(minutes=29, seconds=59), Status.REJECTED, ("1 min to go",)),
        (timedelta(minutes=10), Status.REJECTED, ("20 min to go",)),
    ],
)
def test_the_timer_needs_the_full_time(
    took: timedelta, status: Status, reasons: tuple[str, ...]
) -> None:
    evidence = Evidence(NOON + took, started_at=NOON, minutes=30)
    result = TimerVerifier().verify(evidence)
    assert (result.status, result.reasons) == (status, reasons)


def test_a_timer_that_never_started() -> None:
    result = TimerVerifier().verify(Evidence(NOON, minutes=30))
    assert result.reasons == ("Start the timer first",)


def test_the_factory_picks_by_method() -> None:
    honor = HonorVerifier()
    factory = VerifierFactory({VerificationMethod.HONOR: honor})
    assert factory.for_method(VerificationMethod.HONOR) is honor
    with pytest.raises(NoVerifier):
        factory.for_method(VerificationMethod.PHOTO)
