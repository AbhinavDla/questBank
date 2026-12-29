from datetime import date

import pytest

from questbank.ledger.money import Money
from questbank.ledger.pledge import (
    Pledge,
    PledgeAlreadyActive,
    PledgeStatus,
    open_pledge,
)

START = date(2027, 1, 9)


def test_valid_pledge() -> None:
    p = Pledge(user_id=1, amount=Money(5_000), start=START, end=date(2027, 1, 15))
    assert p.status is PledgeStatus.ACTIVE


def test_zero_pledge_is_rejected() -> None:
    with pytest.raises(ValueError):
        Pledge(user_id=1, amount=Money(0), start=START, end=date(2027, 1, 15))


def test_pledge_ending_before_it_starts_is_rejected() -> None:
    with pytest.raises(ValueError):
        Pledge(user_id=1, amount=Money(100), start=START, end=date(2027, 1, 8))


@pytest.mark.parametrize(
    ("end", "ok"),
    [
        (date(2027, 1, 14), False),  # 6 days
        (date(2027, 1, 15), True),  # 7 days
        (date(2027, 3, 9), True),  # 60 days
        (date(2027, 3, 10), False),  # 61 days
    ],
)
def test_pledge_length_is_7_to_60_days(end: date, ok: bool) -> None:
    if ok:
        Pledge(user_id=1, amount=Money(100), start=START, end=end)
    else:
        with pytest.raises(ValueError):
            Pledge(user_id=1, amount=Money(100), start=START, end=end)


def test_second_active_pledge_is_rejected() -> None:
    first = open_pledge(1, Money(5_000), START, date(2027, 1, 15), existing=[])
    with pytest.raises(PledgeAlreadyActive):
        open_pledge(1, Money(100), START, date(2027, 1, 15), existing=[first])


def test_another_users_pledge_does_not_block() -> None:
    theirs = open_pledge(2, Money(5_000), START, date(2027, 1, 15), existing=[])
    mine = open_pledge(1, Money(100), START, date(2027, 1, 15), existing=[theirs])
    assert mine.user_id == 1


def test_a_finished_pledge_does_not_block() -> None:
    old = Pledge(
        1, Money(100), date(2026, 12, 1), date(2026, 12, 7), PledgeStatus.COMPLETED
    )
    new = open_pledge(1, Money(100), START, date(2027, 1, 15), existing=[old])
    assert new.status is PledgeStatus.ACTIVE
