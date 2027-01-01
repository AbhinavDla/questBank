from typing import Any

import pytest
from fastapi.testclient import TestClient

from questbank.helpers.claude import AiLimitReached
from tests.fake_claude import FakeClaude

DRAFT = {
    "is_a_fine_task": True,
    "steps": ["Tune the guitar", "Play one scale", "Play one song"],
    "link_numbers": [1, 7],  # there is no 7
    "proof": "timer",
    "proof_reason": "It's practice",
}


def results(*urls: str) -> list[Any]:
    found = [
        {
            "type": "web_search_result",
            "title": f"Guide {n}",
            "url": url,
            "encrypted_content": "x",
            "page_age": None,
        }
        for n, url in enumerate(urls)
    ]
    return [{"type": "web_search_tool_result", "tool_use_id": "s", "content": found}]


@pytest.fixture
def task(alice: TestClient) -> str:
    quest = {"title": "Practice guitar", "days_of_week": [*range(1, 8)]}
    alice.post("/quests", json=quest)
    occurrence = alice.get("/today").json()["occurrences"][0]["id"]
    return f"/occurrences/{occurrence}"


def test_links_come_from_the_search(
    alice: TestClient, task: str, claude: FakeClaude
) -> None:
    claude.will_send(results("http://old.example"), stop="pause_turn")
    claude.will_send(results("https://a.example", "https://b.example"))
    claude.will_say(DRAFT)
    plan = alice.post(f"{task}/plan").json()["plan"]
    assert [link["url"] for link in plan["links"]] == ["https://b.example"]
    assert [step["done"] for step in plan["steps"]] == [False] * 3
    assert plan["proof"] == "timer"
    # The model saw titles with numbers, and no address
    assert "1. Guide 1" in str(claude.requests[2]["messages"])
    assert "b.example" not in str(claude.requests[2]["messages"])
    assert {call.purpose for call in claude.calls} == {"search", "plan"}


def test_a_failed_search_still_gives_a_plan(
    alice: TestClient, task: str, claude: FakeClaude
) -> None:
    claude.will_fail()
    claude.will_say(DRAFT)
    plan = alice.post(f"{task}/plan").json()["plan"]
    assert (len(plan["steps"]), plan["links"]) == (3, [])


def test_ticks_stay(alice: TestClient, task: str, claude: FakeClaude) -> None:
    claude.will_send([])
    claude.will_say(DRAFT)
    alice.post(f"{task}/plan")
    alice.patch(f"{task}/plan/steps/1", json={"done": True})
    steps = alice.get(f"{task}/helper").json()["plan"]["steps"]
    assert [step["done"] for step in steps] == [False, True, False]
    missing = alice.patch(f"{task}/plan/steps/9", json={"done": True})
    assert missing.status_code == 404


def test_not_every_title_gets_a_plan(
    alice: TestClient, task: str, claude: FakeClaude
) -> None:
    claude.will_send([])
    claude.will_say({**DRAFT, "is_a_fine_task": False})
    assert alice.post(f"{task}/plan").json()["error"]["code"] == "no_plan"
    assert alice.get(f"{task}/helper").json()["plan"] is None


def test_the_daily_limit(
    alice: TestClient, task: str, claude: FakeClaude, monkeypatch: pytest.MonkeyPatch
) -> None:
    def used_up(user: object) -> None:
        raise AiLimitReached()

    monkeypatch.setattr("questbank.helpers.general.count_ai_use", used_up)
    response = alice.post(f"{task}/plan")
    assert (response.status_code, response.json()["error"]["code"]) == (429, "ai_limit")


def test_without_ai_there_are_tips(alice: TestClient, task: str) -> None:
    view = alice.get(f"{task}/helper").json()
    assert (len(view["tips"]), view["plan"]) == (3, None)
    assert alice.post(f"{task}/plan").status_code == 503


def test_not_mine_and_logged_out(
    bob: TestClient, client: TestClient, task: str
) -> None:
    assert bob.post(f"{task}/plan").status_code == 404
    tick = {"done": True}
    assert bob.patch(f"{task}/plan/steps/0", json=tick).status_code == 404
    client.cookies.clear()
    assert client.post(f"{task}/plan").status_code == 401
    assert client.patch(f"{task}/plan/steps/0", json=tick).status_code == 401
