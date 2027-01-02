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


@pytest.mark.parametrize(
    ("sentence", "status"),
    [
        ("Read 20 pages", Status.ACCEPTED),
        ("done", Status.REJECTED),
        ("          ", Status.REJECTED),  # ten spaces are not a sentence
    ],
)
def test_honor_needs_a_sentence(sentence: str, status: Status) -> None:
    result = HonorVerifier().verify(Evidence(sentence=sentence))
    assert result.status is status


@pytest.mark.parametrize(
    ("seconds", "status", "reasons"),
    [
        (30 * 60, Status.ACCEPTED, ()),
        (30 * 60 - 1, Status.REJECTED, ("1 min to go",)),
        (10 * 60, Status.REJECTED, ("20 min to go",)),
    ],
)
def test_the_timer_needs_the_full_time(
    seconds: int, status: Status, reasons: tuple[str, ...]
) -> None:
    evidence = Evidence(seconds=seconds, needed=30)
    result = TimerVerifier().verify(evidence)
    assert (result.status, result.reasons) == (status, reasons)


def test_a_timer_that_never_started() -> None:
    result = TimerVerifier().verify(Evidence(needed=30))
    assert result.reasons == ("Start the timer first",)


def test_the_factory_picks_by_method() -> None:
    honor = HonorVerifier()
    factory = VerifierFactory({VerificationMethod.HONOR: honor})
    assert factory.for_method(VerificationMethod.HONOR) is honor
    with pytest.raises(NoVerifier):
        factory.for_method(VerificationMethod.PHOTO)
