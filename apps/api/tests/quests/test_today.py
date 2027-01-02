from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from questbank.identity.domain import User
from questbank.identity.repository import UserRepository
from questbank.quests.domain import Quest, local_day
from questbank.quests.repository import QuestRepository
from questbank.quests.service import QuestService

MONDAY = date(2027, 1, 4)


@pytest.mark.parametrize("weekday", range(1, 8))
def test_is_due_only_on_its_weekdays(weekday: int) -> None:
    quest = Quest(uuid4(), "Gym", frozenset({1, 3, 5}))
    day = MONDAY.replace(day=3 + weekday)
    assert quest.is_due_on(day) is (weekday in {1, 3, 5})


def test_one_instant_is_two_different_days() -> None:
    instant = datetime(2027, 1, 5, 7, 30, tzinfo=UTC)  # 11:30 PM Monday in LA
    assert local_day(instant, "America/Los_Angeles") == date(2027, 1, 4)
    assert local_day(instant, "Asia/Tokyo") == date(2027, 1, 5)


def test_a_naive_datetime_is_refused() -> None:
    with pytest.raises(ValueError):
        local_day(datetime(2027, 1, 5, 7, 30), "UTC")


def add_user(session: Session, email: str, timezone: str) -> User:
    user = User(email=email, password_hash="x", display_name="U", timezone=timezone)
    UserRepository(session).add(user)
    return user


def test_today_follows_each_users_clock(session: Session) -> None:
    service = QuestService(
        session,
        QuestRepository(session),
        lambda: datetime(2027, 1, 5, 7, 30, tzinfo=UTC),
    )
    la = add_user(session, "la@example.com", "America/Los_Angeles")
    tokyo = add_user(session, "tokyo@example.com", "Asia/Tokyo")
    for user in (la, tokyo):
        service.create(user, "Gym", frozenset({1}))  # Mondays only

    assert [o.quest.title for o, _ in service.today(la)[1]] == ["Gym"]
    assert service.today(tokyo)[1] == []  # already Tuesday there


def test_create_then_today_over_http(alice: TestClient) -> None:
    every_day = {"title": "Apply to 10 internships", "days_of_week": [*range(1, 8)]}
    created = alice.post("/quests", json=every_day)
    assert created.status_code == 201
    assert created.json()["target_count"] == 10
    assert len(alice.get("/today").json()["occurrences"]) == 1


def test_no_weekday_is_a_422(alice: TestClient) -> None:
    response = alice.post("/quests", json={"title": "Gym", "days_of_week": []})
    assert response.status_code == 422


def test_logged_out_is_a_401(client: TestClient) -> None:
    assert client.get("/today").status_code == 401


def test_bob_never_sees_alices_quests(alice: TestClient, bob: TestClient) -> None:
    alice.post("/quests", json={"title": "Gym", "days_of_week": [*range(1, 8)]})
    assert bob.get("/today").json()["occurrences"] == []


def test_days_stay_planned_ahead_after_a_long_break(session: Session) -> None:
    now = datetime(2027, 1, 4, 12, tzinfo=UTC)
    service = QuestService(session, QuestRepository(session), lambda: now)
    user = add_user(session, "away@example.com", "UTC")
    service.create(user, "Gym", frozenset(range(1, 8)))

    now = datetime(2027, 2, 15, 12, tzinfo=UTC)  # six weeks later
    day, rows = service.today(user)
    assert (day, len(rows)) == (date(2027, 2, 15), 1)


def test_progress_counts_what_is_due(alice: TestClient) -> None:
    assert alice.get("/today").json()["progress"]["percent"] == 100  # nothing due
    alice.post("/quests", json={"title": "Gym", "days_of_week": [*range(1, 8)]})
    progress = alice.get("/today").json()["progress"]
    assert progress == {"done": 0, "total": 1, "percent": 0}


def test_my_own_order(alice: TestClient, bob: TestClient) -> None:
    ids = {}
    for title in ("Meditate", "Read", "Stretch"):
        body = {"title": title, "days_of_week": [*range(1, 8)]}
        ids[title] = alice.post("/quests", json=body).json()["id"]

    def titles() -> list[str]:
        return [o["title"] for o in alice.get("/today").json()["occurrences"]]

    assert titles() == ["Meditate", "Read", "Stretch"]
    wanted = {"quest_ids": [ids["Stretch"], ids["Meditate"], ids["Read"]]}
    assert alice.put("/quests/order", json=wanted).status_code == 204
    assert titles() == ["Stretch", "Meditate", "Read"]
    # Bob can send Alice's IDs, and nothing happens
    bob.put("/quests/order", json={"quest_ids": [ids["Read"]]})
    assert titles() == ["Stretch", "Meditate", "Read"]
