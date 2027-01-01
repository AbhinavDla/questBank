from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.identity.repository import UserRepository
from questbank.ledger.domain import Account
from questbank.quests.check_in import CheckRejected, NotToday
from questbank.quests.makeups import covered, units_needed
from questbank.quests.models import MakeupRow, OccurrenceRow
from questbank.quests.task_types import VerificationMethod
from tests.world import World

LOCKED, AT_RISK = Account.LOCKED, Account.AT_RISK
EARNED, FORFEITED = Account.EARNED_BACK, Account.FORFEITED
WALLET, ROLLOVER = Account.WALLET, Account.ROLLOVER_PENDING


@pytest.fixture
def world(session: Session) -> World:
    return World(session)


@pytest.mark.parametrize(
    ("needs", "units", "done"),
    [
        ([30, 30], 29, 0),
        ([30, 30], 45, 1),  # today is paid first
        ([30, 30], 60, 2),
        ([0, 0], None, 2),  # cooking once covers yesterday too
        ([], 10, 0),
    ],
)
def test_what_a_proof_covers(needs: list[int], units: int | None, done: int) -> None:
    assert covered(needs, units) == done


def test_units_come_from_the_method() -> None:
    assert units_needed(VerificationMethod.TIMER, 40) == 40
    assert units_needed(VerificationMethod.APPLICATION_LOG, None) == 1
    assert units_needed(VerificationMethod.HONOR, 40) == 0


def test_a_day_closes_at_three_in_the_morning(world: World) -> None:
    world.quest("Meditate")
    world.pledge(7000)
    world.go_to(1, hour=2)
    world.settle()
    assert world.money(LOCKED, AT_RISK) == (7000, 0)
    world.go_to(1, hour=3)
    world.settle()
    world.settle()  # twice changes nothing
    assert world.money(LOCKED, AT_RISK) == (6000, 1000)


def test_one_makeup_then_forfeit(world: World) -> None:
    world.quest("Meditate", frozenset({1, 3}))  # Monday and Wednesday
    world.pledge(1000)
    world.go_to(1)
    world.settle()
    assert world.today() == [("Meditate", "missed", True)]  # a card of its own
    world.go_to(2)
    world.settle()
    assert world.money(LOCKED, AT_RISK, FORFEITED) == (500, 0, 500)
    assert world.today() == [("Meditate", "pending", False)]
    assert len(world.db.scalars(select(MakeupRow)).all()) == 1  # no second chance


def test_a_makeup_card_refunds_the_share(world: World) -> None:
    world.quest("Meditate", frozenset({1}))
    world.pledge(1000)
    world.go_to(1)
    world.settle()
    world.honor()
    world.honor()  # a second tap
    assert world.money(AT_RISK, EARNED) == (0, 1000)


def test_doing_today_covers_a_merged_makeup(world: World) -> None:
    world.quest("Meditate")
    world.pledge(7000)
    world.go_to(1)
    world.settle()
    assert world.today() == [("Meditate", "pending", True)]
    world.honor()
    assert world.money(LOCKED, AT_RISK, EARNED) == (5000, 0, 2000)


def test_timed_makeups_add_up(world: World) -> None:
    world.quest("Guitar 30 min")
    world.pledge(7000)
    world.go_to(1)
    world.settle()
    occurrence = world.occurrence()
    started = world.time

    def finish() -> None:
        world.check_in.finish_timer(world.user, occurrence.id)

    _, first, total = world.check_in.start_timer(world.user, occurrence.id)
    assert (first, total) == (30, 60)
    world.time = started + timedelta(minutes=45)
    finish()  # enough for today, not for yesterday as well
    assert world.money(AT_RISK, EARNED) == (1000, 1000)
    with pytest.raises(CheckRejected, match="Start the timer first"):
        finish()  # the same 45 minutes can't be used again
    world.check_in.start_timer(world.user, occurrence.id)
    world.time += timedelta(minutes=30)
    finish()
    assert world.money(AT_RISK, EARNED) == (0, 2000)


def test_a_makeup_is_open_for_one_day_only(world: World) -> None:
    world.quest("Meditate", frozenset({1}))
    world.pledge(1000)
    missed = world.occurrence()
    world.go_to(1)
    world.settle()
    world.go_to(2, hour=1)  # before the next settlement, but after midnight
    with pytest.raises(NotToday):
        world.check_in.honor(world.user, missed.id, "Better late than never")


def test_a_whole_week_to_the_cent(world: World) -> None:
    """Done, done, missed and made up, missed twice, done, done."""
    world.quest("Meditate")
    pledge = world.pledge(5000)  # five shares of 714, then two of 715
    for day, does_it in enumerate([True, True, False, True, False, False, True]):
        world.go_to(day, hour=4)
        world.settle()
        if does_it:
            world.honor()
    # Friday was made up by nobody; Saturday is carried into Sunday.
    assert world.money(LOCKED, AT_RISK, FORFEITED) == (0, 0, 714)
    world.go_to(7, hour=4)
    world.settle()
    assert pledge.status == "completed"
    assert world.money(WALLET, ROLLOVER) == (4286, 714)
    assert world.ledger.paid_into(world.user.id, EARNED, pledge.id) == 4286
    assert world.money(LOCKED, AT_RISK, EARNED, FORFEITED) == (0, 0, 0, 0)


def test_a_pledge_waits_for_its_last_makeup(world: World) -> None:
    world.quest("Meditate")
    pledge = world.pledge(7000)
    for day in range(6):
        world.go_to(day, hour=4)
        world.settle()
        world.honor()
    world.go_to(7, hour=4)  # Sunday was missed
    world.settle()
    assert pledge.status == "closing"
    world.honor()  # Monday's task carries it
    world.go_to(8, hour=4)
    world.settle()
    assert pledge.status == "completed"
    assert world.money(WALLET, ROLLOVER) == (7000, 0)


def test_after_a_week_offline_the_result_is_the_same(world: World) -> None:
    world.quest("Meditate")
    world.pledge(7000)
    world.go_to(20)
    world.settle()
    assert world.money(WALLET, ROLLOVER) == (0, 7000)


def test_people_who_never_open_the_app_keep_their_days(world: World) -> None:
    world.quest("Meditate")
    for day in (10, 20, 30):
        world.go_to(day)
        world.settle()
    last = max(world.db.scalars(select(OccurrenceRow.local_date)))
    assert last >= date(2027, 2, 10) + timedelta(days=7)


def test_two_closing_times_around_the_world(world: World) -> None:
    """The same instant is before 03:00 in one place and after it in another."""
    world.user.timezone = "Asia/Tokyo"  # 9 hours ahead of UTC
    UserRepository(world.db).update_profile(world.user)
    world.go_to(0, hour=1)  # Monday, 10:00 in Tokyo
    world.quest("Meditate")
    world.go_to(0, hour=17)  # Tuesday, 02:00 in Tokyo
    world.settle()
    assert world.db.scalars(select(MakeupRow)).all() == []
    world.go_to(0, hour=18)  # Tuesday, 03:00 in Tokyo
    world.settle()
    assert len(world.db.scalars(select(MakeupRow)).all()) == 1


def test_makeups_are_private(
    client: TestClient, alice: TestClient, bob: TestClient
) -> None:
    assert alice.get("/makeups").json() == []
    bob.post("/auth/logout")
    assert bob.get("/makeups").status_code == 401
