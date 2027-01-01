import pytest
from fastapi.testclient import TestClient

EVERY_DAY = [*range(1, 8)]


def quest(client: TestClient, title: str = "Meditate") -> str:
    body = {"title": title, "days_of_week": EVERY_DAY}
    return str(client.post("/quests", json=body).json()["id"])


def test_what_the_user_picks_beats_the_guess(alice: TestClient) -> None:
    body = {
        "title": "Gym",
        "days_of_week": [1],
        "verification_method": "honor",
        "target_count": 3,
    }
    created = alice.post("/quests", json=body).json()
    assert created["task_type"] == "gym"  # not given, so guessed
    assert (created["verification_method"], created["target_count"]) == ("honor", 3)


def test_the_form_can_ask_for_a_guess(alice: TestClient) -> None:
    guess = alice.get("/task-types/detect?title=Apply to 10 internships").json()
    assert (guess["task_type"], guess["target_count"]) == ("internships", 10)


def test_edit_changes_only_what_is_sent(alice: TestClient) -> None:
    quest_id = quest(alice)
    response = alice.patch(f"/quests/{quest_id}", json={"title": "Breathe"})
    assert response.status_code == 200
    assert response.json()["title"] == "Breathe"
    assert response.json()["days_of_week"] == EVERY_DAY


def test_archiving_clears_the_future_and_can_be_repeated(alice: TestClient) -> None:
    quest_id = quest(alice)
    first = alice.post(f"/quests/{quest_id}/archive").json()
    second = alice.post(f"/quests/{quest_id}/archive").json()
    assert first["archived_at"] == second["archived_at"] is not None
    assert alice.get("/today").json()["occurrences"] == []
    assert alice.get("/quests").json()["items"] == []
    assert len(alice.get("/quests?include_archived=true").json()["items"]) == 1


def test_a_note_for_today(alice: TestClient) -> None:
    quest(alice)
    [occurrence] = alice.get("/today").json()["occurrences"]
    path = f"/occurrences/{occurrence['id']}"
    alice.patch(path, json={"focus_note": "Chest + Back"})
    assert alice.get(path).json()["focus_note"] == "Chest + Back"


def test_bob_cannot_reach_alices_quest(alice: TestClient, bob: TestClient) -> None:
    quest_id = quest(alice)
    occurrence = alice.get("/today").json()["occurrences"][0]["id"]
    assert bob.get(f"/quests/{quest_id}").status_code == 404
    assert bob.patch(f"/quests/{quest_id}", json={"title": "x"}).status_code == 404
    assert bob.post(f"/quests/{quest_id}/archive").status_code == 404
    assert bob.get(f"/occurrences/{occurrence}").status_code == 404
    note = {"focus_note": "mine"}
    assert bob.patch(f"/occurrences/{occurrence}", json=note).status_code == 404


@pytest.mark.parametrize("path", ["/quests", "/today", "/task-types/detect?title=x"])
def test_logged_out_is_a_401(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 401
