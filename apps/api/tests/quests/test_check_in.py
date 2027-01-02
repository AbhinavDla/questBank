import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.verification.models import VerificationRow

EVERY_DAY = [*range(1, 8)]


def first(client: TestClient, title: str = "Meditate") -> str:
    """A new daily quest, and the path of today's occurrence."""
    client.post("/quests", json={"title": title, "days_of_week": EVERY_DAY})
    return f"/occurrences/{client.get('/today').json()['occurrences'][0]['id']}"


def test_honor_twice_changes_nothing(alice: TestClient, session: Session) -> None:
    path = first(alice)
    for _ in range(2):
        response = alice.post(f"{path}/honor", json={"sentence": "Ten quiet minutes"})
        assert response.json()["status"] == "completed"
        assert response.json()["completed_via"] == "honor"
    assert len(session.scalars(select(VerificationRow)).all()) == 1


def test_a_refused_attempt_is_recorded(alice: TestClient, session: Session) -> None:
    response = alice.post(f"{first(alice)}/honor", json={"sentence": "done"})
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Write one full sentence"
    assert session.scalars(select(VerificationRow)).one().status == "rejected"


def test_a_photo_quest_cannot_use_honor(alice: TestClient) -> None:
    response = alice.post(f"{first(alice, 'Gym')}/honor", json={"sentence": "x" * 20})
    assert response.json()["error"]["code"] == "wrong_method"


def test_changing_days_keeps_what_is_already_done(alice: TestClient) -> None:
    path = first(alice)
    alice.post(f"{path}/honor", json={"sentence": "Ten quiet minutes"})
    quest_id = alice.get(path).json()["quest_id"]
    alice.patch(f"/quests/{quest_id}", json={"days_of_week": EVERY_DAY})
    today = alice.get("/today").json()
    assert [o["status"] for o in today["occurrences"]] == ["completed"]
    assert today["progress"]["percent"] == 100


@pytest.mark.parametrize("action", ["honor", "timer", "timer/finish"])
def test_who_may_check_in(
    client: TestClient, alice: TestClient, bob: TestClient, action: str
) -> None:
    path = f"{first(alice)}/{action}"
    body = {"sentence": "I did this for Alice"}
    assert bob.post(path, json=body).status_code == 404
    bob.post("/auth/logout")
    assert bob.post(path, json=body).status_code == 401
