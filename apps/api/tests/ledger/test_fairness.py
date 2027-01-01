"""Rollover, freeze days and the practice week."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from questbank.identity.domain import User
from questbank.ledger.domain import Account
from questbank.ledger.freeze import (
    FreezeService,
    LastPledgeDay,
    NoFreezesLeft,
    TooLateToFreeze,
)
from questbank.ledger.money import Money
from questbank.ledger.policy import respread
from questbank.quests.models import MakeupRow, OccurrenceRow
from tests.helpers import register
from tests.ledger.test_pledge_api import la_today, pledge, ready, terms
from tests.world import MONDAY, World


@pytest.fixture
def world(session: Session) -> World:
    return World(session)


def day(number: int) -> date:
    return MONDAY + timedelta(days=number)


# --- Rollover ---


def test_forfeited_money_joins_the_next_pledge_every_time(world: World) -> None:
    world.quest("Read")
    for round_, locked in enumerate((700, 1400, 2100)):  # nothing done, ever
        world.go_to(round_ * 10)
        world.settle()
        world.pledge(700)
        assert world.money(Account.LOCKED, Account.ROLLOVER_PENDING) == (locked, 0)
        world.go_to(round_ * 10 + 9)
        world.settle()
        assert world.money(Account.ROLLOVER_PENDING) == (locked,)
        assert world.money(Account.WALLET) == (0,)


def test_the_preview_says_so(world: World) -> None:
    world.quest("Read")
    world.pledge(700)
    world.go_to(9)
    world.settle()
    assert world.pledges.rollover(world.user) == Money(700)
    world.pledge(1000)
    shares = select(func.sum(OccurrenceRow.share_cents)).where(
        OccurrenceRow.local_date >= day(9)
    )
    assert world.db.scalar(shares) == 1700


# --- Freeze days ---


def test_a_frozen_share_is_spread_over_the_days_left() -> None:
    shares = respread(Money(858), [Money(857)] * 3)
    assert shares == [Money(1143)] * 3


def test_a_frozen_day_moves_its_money_and_makes_no_makeup(world: World) -> None:
    world.quest("Read")
    pledge = world.pledge(7000)
    freezes = FreezeService(world.db, world.now)
    assert freezes.freeze(world.user, day(2)).left_this_month == 1
    rows = world.db.scalars(
        select(OccurrenceRow)
        .where(OccurrenceRow.pledge_id == pledge.id)
        .order_by(OccurrenceRow.local_date)
    ).all()
    assert rows[2].status == "frozen"
    assert sum(r.share_cents or 0 for r in rows) == 7000
    world.honor()
    world.go_to(1)
    world.honor()
    world.go_to(3)
    world.settle()
    assert world.db.scalars(select(MakeupRow)).all() == []


def test_the_makeup_waits_until_after_the_day_off(world: World) -> None:
    world.quest("Read")
    FreezeService(world.db, world.now).freeze(world.user, day(1))
    world.go_to(1)
    world.settle()  # Monday was missed, and Tuesday is frozen
    assert world.db.scalars(select(MakeupRow.due_date)).all() == [day(2)]


def test_a_new_quest_keeps_the_day_off(world: World) -> None:
    FreezeService(world.db, world.now).freeze(world.user, day(20))
    world.quest("Read")
    world.pledge(3000, days=30)
    status = select(OccurrenceRow.status).where(OccurrenceRow.local_date == day(20))
    assert world.db.scalar(status) is None  # it has no money, so it isn't planned yet
    world.go_to(19)
    world.today()
    assert world.db.scalar(status) == "frozen"


def test_the_limits(world: World) -> None:
    world.quest("Read")
    freezes = FreezeService(world.db, world.now)
    with pytest.raises(TooLateToFreeze):
        freezes.freeze(world.user, day(0))
    freezes.freeze(world.user, day(1))
    freezes.freeze(world.user, day(1))  # a retry doesn't use one up
    freezes.freeze(world.user, day(2))
    with pytest.raises(NoFreezesLeft, match="in January"):
        freezes.freeze(world.user, day(3))
    freezes.freeze(world.user, date(2027, 2, 1))  # a new month


def test_the_last_day_with_money_cant_be_frozen(world: World) -> None:
    world.quest("Read", frozenset({7}))
    world.pledge(1000)
    with pytest.raises(LastPledgeDay):
        FreezeService(world.db, world.now).freeze(world.user, day(6))


def test_freezing_through_the_api(alice: TestClient, client: TestClient) -> None:
    tomorrow = str(la_today() + timedelta(days=1))
    done = alice.post("/me/freeze-days", json={"day": tomorrow})
    assert done.status_code == 201
    assert alice.get("/me/freeze-days").json()["upcoming"] == [tomorrow]
    client.cookies.clear()
    assert client.get("/me/freeze-days").status_code == 401
    body = {"day": tomorrow}
    assert client.post("/me/freeze-days", json=body).status_code == 401


# --- Practice week ---


@pytest.mark.parametrize(
    ("offset", "practising"), [(-1, True), (0, True), (1, False), (None, False)]
)
def test_the_last_day_is_still_practice(offset: int | None, practising: bool) -> None:
    user = User("a@example.com", "x", "A", "UTC")
    if offset is not None:
        user.practice_week_ends_on = MONDAY
    assert user.in_practice_week(MONDAY + timedelta(days=offset or 0)) is practising


def test_no_stakes_in_the_first_week_unless_you_end_it(client: TestClient) -> None:
    new = register(client, "new@example.com", "New", practice=True)
    last = la_today() + timedelta(days=6)
    assert new.get("/me").json()["practice_week_ends_on"] == str(last)
    ready(new)
    assert new.post("/pledges/preview", json=terms()).status_code == 200
    assert pledge(new).json()["error"]["code"] == "practice_week"
    new.post("/me/practice-week/end")
    assert pledge(new).status_code == 201
    new.cookies.clear()
    assert new.post("/me/practice-week/end").status_code == 401
