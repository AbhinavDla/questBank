from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from questbank.ledger.domain import Account
from questbank.ledger.unlock import (
    SENTENCE,
    CooldownNotOver,
    SentenceMismatch,
    UnlockClosed,
    UnlockRow,
    UnlockService,
    UnlockState,
)
from questbank.quests.models import OccurrenceRow
from tests.ledger.test_pledge_api import pledge, ready
from tests.world import World

NOON = datetime(2027, 1, 24, 12, tzinfo=UTC)
DAY = timedelta(hours=24)


@pytest.fixture
def world(session: Session) -> World:
    return World(session)


def fresh() -> UnlockRow:
    return UnlockRow(state=UnlockState.COOLING_DOWN, cooldown_ends_at=NOON + DAY)


def test_waiting_is_the_point() -> None:
    row = fresh()
    with pytest.raises(CooldownNotOver):
        row.complete(NOON + DAY - timedelta(seconds=1))
    row.complete(NOON + DAY)
    with pytest.raises(UnlockClosed):
        row.complete(NOON + DAY)


def test_a_cancelled_request_stays_cancelled() -> None:
    row = fresh()
    row.cancel()
    with pytest.raises(UnlockClosed):
        row.complete(NOON + DAY)


def test_every_cent_leaves_and_the_fee_rolls_over(world: World) -> None:
    world.quest("Read")
    pledge = world.pledge(6000)
    world.honor()
    world.go_to(2)
    world.settle()  # Tuesday was missed: on hold
    earned, held = 857, 6000 - 857
    unlocks = UnlockService(world.db, world.now)
    with pytest.raises(SentenceMismatch):
        unlocks.request(world.user, pledge.id, "I'm ill", "let me out")
    unlocks.request(world.user, pledge.id, "I'm ill", SENTENCE)
    with pytest.raises(CooldownNotOver):
        unlocks.confirm(world.user, pledge.id)
    world.go_to(3)
    unlocks.confirm(world.user, pledge.id)

    at_risk = 857
    fee = (held - at_risk) // 10 + at_risk // 10  # each rounded down
    accounts = (Account.LOCKED, Account.AT_RISK, Account.EARNED_BACK)
    assert world.money(*accounts) == (0, 0, 0)
    assert world.money(Account.WALLET) == (earned + held - fee,)
    assert world.money(Account.ROLLOVER_PENDING) == (fee,)
    assert pledge.status == "unlocked_early"


def test_afterwards_the_quests_go_on_without_money(world: World) -> None:
    world.quest("Read")
    pledge = world.pledge(6000)
    unlocks = UnlockService(world.db, world.now)
    unlocks.request(world.user, pledge.id, "I moved", SENTENCE)
    world.go_to(1)
    unlocks.confirm(world.user, pledge.id)
    world.db.expire_all()
    query = select(OccurrenceRow).order_by(OccurrenceRow.local_date)
    rows = world.db.scalars(query).all()
    assert [r.status for r in rows[:3]] == ["excused", "excused", "pending"]
    assert rows[2].share_cents is None
    world.go_to(4)
    world.settle()  # moves no money, though there's a missed day now
    assert world.money(Account.AT_RISK, Account.FORFEITED) == (0, 0)


def test_the_second_time_takes_72_hours(world: World) -> None:
    world.quest("Read")
    unlocks = UnlockService(world.db, world.now)
    for day, hours in ((0, 24), (3, 72)):
        world.go_to(day)
        pledge = world.pledge(700)
        row = unlocks.request(world.user, pledge.id, "again", SENTENCE)
        assert row.cooldown_ends_at - world.now() == timedelta(hours=hours)
        world.go_to(day + hours // 24)
        unlocks.confirm(world.user, pledge.id)


def test_through_the_api(alice: TestClient, bob: TestClient, session: Session) -> None:
    ready(alice)
    url = f"/pledges/{pledge(alice).json()['id']}/unlock-requests"
    body = {"reason": "I lost my job", "sentence": SENTENCE}
    assert bob.post(url, json=body).status_code == 404
    wrong = alice.post(url, json={**body, "sentence": "no"})
    assert wrong.json()["error"]["code"] == "sentence_mismatch"
    assert alice.post(url, json=body).status_code == 202
    again = alice.post(url, json=body)
    assert again.json()["error"]["code"] == "unlock_already_requested"
    early = alice.post(f"{url}/current/confirm")
    assert early.json()["error"]["code"] == "cooldown_not_over"
    assert alice.get("/pledges").json()[0]["unlock"]["reason"] == "I lost my job"

    assert alice.delete(f"{url}/current").status_code == 204
    assert alice.delete(f"{url}/current").status_code == 404
    assert alice.get("/pledges").json()[0]["unlock"] is None

    alice.post(url, json=body)
    session.execute(update(UnlockRow).values(cooldown_ends_at=NOON - 999 * DAY))
    session.expire_all()
    assert bob.post(f"{url}/current/confirm").status_code == 404
    done = alice.post(f"{url}/current/confirm").json()
    assert (done["status"], done["forfeited_total"]) == ("unlocked_early", 600)
    assert alice.get("/ledger/summary").json()["rollover_pending"] == 600


def test_logged_out_is_a_401(client: TestClient) -> None:
    url = f"/pledges/{uuid4()}/unlock-requests"
    body = {"reason": "why not", "sentence": SENTENCE}
    assert client.post(url, json=body).status_code == 401
    assert client.delete(f"{url}/current").status_code == 401
    assert client.post(f"{url}/current/confirm").status_code == 401
