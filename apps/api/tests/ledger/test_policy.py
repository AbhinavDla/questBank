import pytest
from hypothesis import given
from hypothesis import strategies as st

from questbank.events import EventBus
from questbank.ledger.money import Money
from questbank.ledger.policy import EqualSplit, PayoutPolicy, WeightedSplit


@pytest.mark.parametrize("policy", [EqualSplit(), WeightedSplit()])
@given(
    cents=st.integers(1, 1_000_000),
    weights=st.lists(st.integers(1, 5), min_size=1, max_size=90),
)
def test_shares_always_add_up(
    policy: PayoutPolicy, cents: int, weights: list[int]
) -> None:
    shares = policy.shares(Money(cents), weights)
    assert len(shares) == len(weights)
    assert sum(s.cents for s in shares) == cents


def test_only_matching_handlers_run() -> None:
    bus = EventBus()
    seen: list[int] = []
    bus.subscribe(int, seen.append)
    bus.publish(7)
    bus.publish("ignored")
    assert seen == [7]
