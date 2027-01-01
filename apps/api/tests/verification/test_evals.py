import pytest

from questbank.verification.evals import Case, score


def cases(honest: int, honest_accepted: int, cheats: int, cheats_in: int) -> list[Case]:
    return [Case(f"honest-{n}", True, n < honest_accepted) for n in range(honest)] + [
        Case(f"cheat-{n}", False, n < cheats_in) for n in range(cheats)
    ]


def test_two_numbers_and_the_names() -> None:
    report = score(cases(12, 10, 8, 1))
    assert report.precision == pytest.approx(10 / 11)
    assert report.recall == pytest.approx(10 / 12)
    assert report.cheats_accepted == ("cheat-0",)
    assert report.honest_rejected == ("honest-10", "honest-11")


def test_accepting_nothing_has_perfect_precision_and_no_recall() -> None:
    report = score(cases(12, 0, 8, 0))
    assert (report.precision, report.recall) == (1.0, 0.0)
