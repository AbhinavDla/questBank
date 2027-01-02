from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from questbank.ledger.money import Money
from questbank.ledger.service import PledgeTerms
from questbank.ledger.unlock import SENTENCE, UnlockService
from questbank.screen_time.rules import DayResult, is_lifted, limit_after
from questbank.screen_time.service import ScreenTimeService
from tests.helpers import register
from tests.ledger.test_pledge_api import EVERY_DAY, terms
from tests.world import World


@pytest.mark.parametrize(
    ("scheduled", "completed", "hardcore", "limit"),
    [
        (0, 0, False, None),
        (2, 1, False, 60),
        (3, 1, False, 30),
        (3, 1, True, 15),
        (200, 199, False, 60),  # 99.5% isn't 100%
        (5, 5, True, None),
    ],
)
def test_the_table(
    scheduled: int, completed: int, hardcore: bool, limit: int | None
) -> None:
    assert limit_after(DayResult(scheduled, completed), hardcore) == limit


def test_an_open_makeup_keeps_the_limit_on() -> None:
    assert not is_lifted(DayResult(2, 2), open_makeups=1)
    assert is_lifted(DayResult(2, 2), open_makeups=0)


class Player(World):
    """Two tasks a day, and only screen time at stake."""

    def __init__(self, db: Session) -> None:
        super().__init__(db)
        self.quest("Read")
        self.quest("Draw")
        self.screen = ScreenTimeService(db, self.now)
        today = self.time.date()
        terms = PledgeTerms(
            Money(0), today, today + timedelta(days=6), screen_time=True, honor_ok=True
        )
        self.row = self.pledges.lock(self.user, terms, "screen")

    def limit(self) -> int | None:
        self.db.expire_all()
        policy = self.screen.policy(self.user)
        return policy.limit_minutes if policy else None


@pytest.fixture
def player(session: Session) -> Player:
    return Player(session)


def test_half_a_day_costs_an_hour_before_the_night_is_over(player: Player) -> None:
    assert player.screen.policy(player.user) is None  # the first day
    player.honor(0)
    player.go_to(1, hour=1)  # before 3 a.m., so nothing is settled
    assert player.limit() == 60
    player.honor(0)
    player.honor(1)
    assert player.limit() == 60  # yesterday is still open


def test_the_limit_lifts_with_the_last_task(player: Player) -> None:
    player.honor(0)
    player.go_to(1)
    player.settle()
    player.honor(0)
    assert player.limit() == 60
    player.honor(1)  # today's, and yesterday's makeup with it
    policy = player.screen.policy(player.user)
    assert policy is not None
    assert (policy.limit_minutes, policy.lifted_at) == (None, player.now())


def test_history_and_an_unlock(player: Player) -> None:
    for day in range(1, 4):
        player.go_to(day)
        player.settle()
    limits = [limit for _, limit in player.screen.history(player.user)]
    assert limits == [30, 30, 30]
    unlocks = UnlockService(player.db, player.now)
    unlocks.request(player.user, player.row.id, "no phone", SENTENCE)
    player.go_to(4)
    unlocks.confirm(player.user, player.row.id)
    assert player.screen.policy(player.user) is None


def test_no_money_needed(alice: TestClient) -> None:
    alice.post("/quests", json={"title": "Read", "days_of_week": EVERY_DAY})
    alice.patch("/me", json={"money_stake_enabled": False, "hardcore_mode": True})
    nothing = {**terms(0), "screen_time_enabled": False}
    headers = {"Idempotency-Key": "nothing-1"}
    refused = alice.post("/pledges", json=nothing, headers=headers)
    assert refused.json()["error"]["code"] == "bad_pledge"
    body = {**terms(0), "screen_time_enabled": True}
    locked = alice.post("/pledges", json=body, headers=headers)
    assert locked.status_code == 201
    assert alice.get("/today").json()["occurrences"][0]["share_cents"] is None
    softer = alice.patch("/me", json={"hardcore_mode": False})
    assert softer.json()["error"]["code"] == "active_pledge"


def test_the_practice_week_shows_what_would_be(client: TestClient) -> None:
    new = register(client, "new@example.com", "New", practice=True)
    policy = new.get("/me/screen-time-policy").json()
    assert (policy["applies"], policy["limit_minutes"]) == (False, None)
    assert new.post("/me/screen-time-policy/confirmations").status_code == 204
    assert new.get("/me/screen-time-policy").json()["set_confirmed_at"] is not None


def test_my_policy_is_mine(alice: TestClient, client: TestClient) -> None:
    assert alice.get("/me/screen-time-policy").json() is None
    client.cookies.clear()
    for url in ("/me/screen-time-policy", "/me/screen-time-days"):
        assert client.get(url).status_code == 401
    url = "/me/screen-time-policy/confirmations"
    assert client.post(url).status_code == 401
