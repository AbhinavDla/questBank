from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from questbank.quests.domain import local_day

EVERY_DAY = [*range(1, 8)]


def la_today() -> date:
    return local_day(datetime.now(UTC), "America/Los_Angeles")


def ready(client: TestClient) -> None:
    """One daily quest and $100 in the wallet."""
    client.post("/quests", json={"title": "Meditate", "days_of_week": EVERY_DAY})
    headers = {"Idempotency-Key": "deposit-0001"}
    client.post("/wallet/deposits", json={"amount_cents": 10_000}, headers=headers)


def terms(cents: int = 6000, days: int = 7) -> dict[str, object]:
    first = la_today()
    last = first + timedelta(days=days - 1)
    days_and_money = {"starts_on": str(first), "ends_on": str(last)}
    return {"money_cents": cents, "honor_ok": True, **days_and_money}


def pledge(client: TestClient, cents: int = 6000, key: str | None = None) -> Response:
    headers = {"Idempotency-Key": key or str(uuid4())}
    return client.post("/pledges", json=terms(cents), headers=headers)


def test_a_retried_pledge_locks_money_once(alice: TestClient) -> None:
    ready(alice)
    first, retry = pledge(alice, key="tap-00001"), pledge(alice, key="tap-00001")
    assert (first.status_code, retry.status_code) == (201, 201)
    assert first.json() == retry.json()
    summary = alice.get("/ledger/summary").json()
    assert (summary["wallet"], summary["locked"]) == (4000, 6000)


def test_a_second_pledge_is_a_409_and_moves_nothing(alice: TestClient) -> None:
    ready(alice)
    pledge(alice, 5000)
    response = pledge(alice, 1000)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "active_pledge_exists"
    assert alice.get("/ledger/summary").json()["locked"] == 5000


def test_an_empty_wallet_is_a_409_and_leaves_no_pledge(alice: TestClient) -> None:
    ready(alice)
    assert pledge(alice, 10_001).json()["error"]["code"] == "insufficient_wallet"
    assert pledge(alice, 10_000).status_code == 201  # nothing half-made is in the way


@pytest.mark.parametrize("days", [1, 6, 61])
def test_a_pledge_runs_7_to_60_days(alice: TestClient, days: int) -> None:
    ready(alice)
    response = alice.post("/pledges/preview", json=terms(days=days))
    assert response.json()["error"]["code"] == "bad_pledge"


def test_bob_sees_only_his_own_money(alice: TestClient, bob: TestClient) -> None:
    ready(alice)
    pledge_id = pledge(alice).json()["id"]
    assert set(bob.get("/ledger/summary").json().values()) == {0}
    assert bob.get("/ledger/transactions").json()["items"] == []
    assert bob.get("/pledges").json() == []
    assert bob.get(f"/pledges/{pledge_id}").status_code == 404


def test_the_preview_is_what_gets_locked(alice: TestClient) -> None:
    ready(alice)
    preview = alice.post("/pledges/preview", json=terms(5000)).json()
    cents = [share["share_cents"] for share in preview["shares"]]
    assert cents == [714, 714, 714, 714, 714, 715, 715]
    assert preview["total_cents"] == sum(cents) == 5000
    assert alice.get("/pledges").json() == []  # looking costs nothing

    pledge(alice, 5000)
    assert alice.get("/today").json()["occurrences"][0]["share_cents"] == 714


def test_a_pledge_can_cover_some_quests(alice: TestClient, bob: TestClient) -> None:
    ready(alice)
    other = alice.post("/quests", json={"title": "Read", "days_of_week": EVERY_DAY})
    chosen = {**terms(), "quest_ids": [other.json()["id"]]}
    shares = alice.post("/pledges/preview", json=chosen).json()["shares"]
    assert {share["title"] for share in shares} == {"Read"}
    assert bob.post("/pledges/preview", json=chosen).status_code == 404


def test_a_day_that_is_already_done_carries_no_money(alice: TestClient) -> None:
    ready(alice)
    today = alice.get("/today").json()["occurrences"][0]
    path = f"/occurrences/{today['id']}/honor"
    alice.post(path, json={"sentence": "Ten quiet minutes"})
    shares = alice.post("/pledges/preview", json=terms()).json()["shares"]
    assert len(shares) == 6


def test_no_tasks_in_the_period_is_a_422(alice: TestClient) -> None:
    response = alice.post("/pledges/preview", json=terms())
    assert response.json()["error"]["code"] == "no_occurrences_in_period"


def test_a_locked_pledge_protects_its_rules(alice: TestClient) -> None:
    ready(alice)
    pledge_id = pledge(alice).json()["id"]
    quest = f"/quests/{alice.get('/quests').json()['items'][0]['id']}"
    for response in (
        alice.patch(f"/pledges/{pledge_id}", json={"money_cents": 1}),
        alice.patch(quest, json={"days_of_week": [1]}),
        alice.patch(quest, json={"verification_method": "photo"}),
        alice.post(f"{quest}/archive"),
        alice.patch("/me", json={"money_stake_enabled": False}),
    ):
        assert response.status_code == 409
    # A new name or a higher target weakens nothing
    assert alice.patch(quest, json={"title": "Sit still"}).status_code == 200
    assert alice.patch(quest, json={"target_count": 5}).status_code == 200
    assert alice.patch(quest, json={"target_count": 3}).status_code == 409


def test_history_explains_every_cent(alice: TestClient) -> None:
    ready(alice)
    pledge(alice)
    lock, deposit = alice.get("/ledger/transactions").json()["items"]
    assert (lock["description"], deposit["description"]) == (
        "Pledge locked",
        "Money set aside",
    )
    assert [(e["account"], e["amount_cents"]) for e in lock["entries"]] == [
        ("wallet", -6000),
        ("locked", 6000),
    ]


def test_without_the_money_stake_nothing_can_be_locked(alice: TestClient) -> None:
    ready(alice)
    alice.patch("/me", json={"money_stake_enabled": False})
    headers = {"Idempotency-Key": "deposit-0002"}
    deposit = alice.post("/wallet/deposits", json={"amount_cents": 1}, headers=headers)
    for refused in (pledge(alice), deposit):
        assert refused.status_code == 403
        assert refused.json()["error"]["code"] == "money_stake_off"


@pytest.mark.parametrize("cents", [0, -5, 12.5, "100", 100_001])
def test_bad_amounts_are_422(alice: TestClient, cents: object) -> None:
    headers = {"Idempotency-Key": "deposit-0001"}
    body = {"amount_cents": cents}
    response = alice.post("/wallet/deposits", json=body, headers=headers)
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/ledger/summary"),
        ("GET", "/ledger/transactions"),
        ("GET", "/pledges"),
        ("POST", "/pledges"),
        ("POST", "/pledges/preview"),
        ("POST", "/wallet/deposits"),
    ],
)
def test_logged_out_is_a_401(client: TestClient, method: str, path: str) -> None:
    assert client.request(method, path).status_code == 401


def test_checking_in_pays_that_days_share(alice: TestClient) -> None:
    ready(alice)
    pledge_id = pledge(alice).json()["id"]
    [occurrence] = alice.get("/today").json()["occurrences"]
    for _ in range(2):
        alice.post(
            f"/occurrences/{occurrence['id']}/honor",
            json={"sentence": "Ten quiet minutes"},
        )
    summary = alice.get("/ledger/summary").json()
    assert (summary["earned_back"], summary["locked"]) == (857, 5143)
    progress = alice.get(f"/pledges/{pledge_id}").json()
    assert (progress["earned_back"], progress["locked"]) == (857, 5143)
    newest = alice.get("/ledger/transactions").json()["items"][0]["description"]
    assert newest.startswith("Meditate, ") and newest.endswith(": earned back")


def test_a_heavier_quest_carries_more(alice: TestClient) -> None:
    ids = [
        alice.post("/quests", json={"title": t, "days_of_week": EVERY_DAY}).json()["id"]
        for t in ("Study", "Read")
    ]
    body = {**terms(4200), "weights": {ids[0]: 2}}
    shares = alice.post("/pledges/preview", json=body).json()["shares"]
    worth = {share["title"]: share["share_cents"] for share in shares}
    assert worth == {"Study": 400, "Read": 200}


def test_honor_quests_need_a_yes(alice: TestClient) -> None:
    ready(alice)  # Meditate: nobody can check that
    headers = {"Idempotency-Key": "honor-0001"}
    unsaid = {**terms(), "honor_ok": False}
    refused = alice.post("/pledges", json=unsaid, headers=headers)
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "honor_not_accepted"
    assert alice.post("/pledges/preview", json=unsaid).status_code == 200
    gym = alice.post("/quests", json={"title": "Gym", "days_of_week": EVERY_DAY})
    provable = {**unsaid, "quest_ids": [gym.json()["id"]]}
    assert alice.post("/pledges", json=provable, headers=headers).status_code == 201


def test_how_it_went(alice: TestClient, bob: TestClient) -> None:
    ready(alice)
    pledge_id = pledge(alice).json()["id"]
    url = f"/pledges/{pledge_id}/result"
    assert alice.get(url).json()["percent"] is None  # nothing decided yet
    task = alice.get("/today").json()["occurrences"][0]
    done = alice.post(f"/occurrences/{task['id']}/honor", json={"sentence": "Ten min"})
    assert done.status_code == 422  # too short a sentence
    sentence = {"sentence": "Ten minutes, on the floor"}
    card = alice.post(f"/occurrences/{task['id']}/honor", json=sentence).json()
    assert card["completed_at"] is not None
    assert alice.get(url).json() == {
        "percent": 100,
        "best_streak": 1,
        "makeups_done": 0,
        "quest_ids": [task["quest_id"]],
    }
    assert bob.get(url).status_code == 404
    bob.post("/auth/logout")
    assert bob.get(url).status_code == 401
