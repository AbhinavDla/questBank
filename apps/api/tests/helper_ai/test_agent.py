from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from questbank.ai import ClaudeUnavailable
from questbank.helpers.agent import MAX_ROUNDS, Tool, run_agent
from tests.fake_claude import FakeClaude

ECHO = {"echo": Tool("Repeats a word", lambda word: f"{word}!", {"word": "Any word"})}


def wants(name: str, **arguments: str) -> list[Any]:
    return [{"type": "tool_use", "id": "t1", "name": name, "input": arguments}]


def says(words: str) -> list[Any]:
    return [{"type": "text", "text": words}]


def run(claude: FakeClaude) -> str:
    return run_agent(claude.door, "test", uuid4(), "Be brief.", "Hi", ECHO)


def test_the_result_of_a_tool_goes_back(claude: FakeClaude) -> None:
    claude.will_send(wants("echo", word="hey"), stop="tool_use")
    claude.will_send(says("Done"))
    assert run(claude) == "Done"
    question, request, result = claude.requests[1]["messages"]
    assert request["content"][0]["name"] == "echo"  # its own request goes back too
    assert result["content"][0]["content"] == "hey!"


@pytest.mark.parametrize("broken", [wants("nothing"), wants("echo", wrong="x")])
def test_a_broken_call_is_reported_not_raised(
    claude: FakeClaude, broken: list[Any]
) -> None:
    claude.will_send(broken, stop="tool_use")
    claude.will_send(says("Sorry"))
    assert run(claude) == "Sorry"
    assert claude.requests[1]["messages"][2]["content"][0]["is_error"] is True


def test_it_stops_in_the_end(claude: FakeClaude) -> None:
    for _ in range(MAX_ROUNDS):
        claude.will_send(wants("echo", word="again"), stop="tool_use")
    with pytest.raises(ClaudeUnavailable):
        run(claude)
    assert len(claude.calls) == MAX_ROUNDS  # every round was paid for


def test_the_coach_reads_only_my_numbers(
    alice: TestClient, bob: TestClient, claude: FakeClaude
) -> None:
    for client, weight in ((alice, 60), (bob, 200)):
        gym = {"title": "Gym", "days_of_week": [*range(1, 8)]}
        client.post("/quests", json=gym)
        task = client.get("/today").json()["occurrences"][0]["id"]
        (bench,) = client.get("/exercises", params={"q": "Barbell row"}).json()
        body = {"exercise_id": bench["id"], "weight": weight, "reps": 5}
        client.post(f"/occurrences/{task}/sets", json=body)
    claude.will_send(
        [
            *wants("get_lift_history", exercise="barbell row"),
            {**wants("get_recent_workouts")[0], "id": "t2"},
        ],
        stop="tool_use",
    )
    claude.will_send(says("Try 62.5 kg"))
    response = alice.post("/me/coach", json={"question": "How heavy should I row?"})
    assert response.json() == {"answer": "Try 62.5 kg"}
    history, workouts = claude.requests[1]["messages"][2]["content"]
    assert "60.0 kg x 5" in history["content"]
    assert "200" not in history["content"] + workouts["content"]


def test_coach_errors(alice: TestClient, client: TestClient) -> None:
    question = {"question": "How heavy?"}
    assert alice.post("/me/coach", json=question).status_code == 503  # AI is off
    assert alice.post("/me/coach", json={"question": ""}).status_code == 422
    client.cookies.clear()
    assert client.post("/me/coach", json=question).status_code == 401
