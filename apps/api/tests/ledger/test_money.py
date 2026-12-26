import pytest

from questbank.ledger.money import Money


def test_adding_two_amounts_gives_their_sum() -> None:
    assert Money(500) + Money(250) == Money(750)


def test_negative_cents_are_rejected() -> None:
    with pytest.raises(ValueError):
        Money(-1)


def test_zero_is_allowed() -> None:
    assert Money(0).cents == 0


def test_floats_and_bools_are_rejected() -> None:
    with pytest.raises(TypeError):
        Money(5.0)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Money(True)


def test_subtracting_gives_the_difference() -> None:
    assert Money(750) - Money(250) == Money(500)


def test_subtracting_more_than_you_have_is_rejected() -> None:
    with pytest.raises(ValueError):
        Money(100) - Money(500)


def test_money_is_immutable() -> None:
    m = Money(100)
    with pytest.raises(AttributeError):
        m.cents = 5  # type: ignore[misc]


@pytest.mark.parametrize(
    ("total", "parts", "expected"),
    [
        (1000, 3, [333, 333, 334]),
        (1000, 4, [250, 250, 250, 250]),
        (1001, 3, [333, 334, 334]),
        (2, 3, [0, 1, 1]),
        (500, 1, [500]),
    ],
)
def test_split_floors_then_gives_leftover_cents_to_the_last_shares(
    total: int, parts: int, expected: list[int]
) -> None:
    assert Money(total).split(parts) == [Money(c) for c in expected]


@pytest.mark.parametrize("total", [0, 1, 999, 1000, 1001, 123457])
@pytest.mark.parametrize("parts", [1, 2, 3, 7])
def test_split_never_loses_or_creates_a_cent(total: int, parts: int) -> None:
    shares = Money(total).split(parts)
    assert sum(s.cents for s in shares) == total


def test_split_into_zero_parts_is_rejected() -> None:
    with pytest.raises(ValueError):
        Money(1000).split(0)


def test_split_weighted_follows_the_weights() -> None:
    assert Money(1000).split_weighted([2, 1, 1]) == [Money(500), Money(250), Money(250)]


def test_split_weighted_uses_the_same_leftover_rule() -> None:
    assert Money(1000).split_weighted([1, 1, 1]) == [Money(333), Money(333), Money(334)]


def test_split_weighted_rejects_all_zero_weights() -> None:
    with pytest.raises(ValueError):
        Money(1000).split_weighted([0, 0])


@pytest.mark.parametrize(
    ("cents", "text"),
    [(1234, "$12.34"), (5, "$0.05"), (0, "$0.00"), (123456, "$1,234.56")],
)
def test_str_shows_dollars_and_cents(cents: int, text: str) -> None:
    assert str(Money(cents)) == text
