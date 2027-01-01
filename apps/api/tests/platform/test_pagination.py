import pytest
from fastapi.testclient import TestClient


def test_pages_cover_everything_once(alice: TestClient) -> None:
    for n in range(5):
        alice.post("/quests", json={"title": f"Read {n}", "days_of_week": [1]})
    seen: list[str] = []
    url = "/quests?limit=2"
    for _ in range(3):
        page = alice.get(url).json()
        seen += [q["title"] for q in page["items"]]
        url = f"/quests?limit=2&cursor={page['next_cursor']}"
    assert page["next_cursor"] is None
    assert seen == ["Read 4", "Read 3", "Read 2", "Read 1", "Read 0"]


def test_something_new_on_top_moves_nothing(alice: TestClient) -> None:
    for n in range(4):
        alice.post("/quests", json={"title": f"Read {n}", "days_of_week": [1]})
    first = alice.get("/quests?limit=2").json()
    alice.post("/quests", json={"title": "New", "days_of_week": [1]})
    second = alice.get(f"/quests?limit=2&cursor={first['next_cursor']}").json()
    assert [q["title"] for q in second["items"]] == ["Read 1", "Read 0"]


@pytest.mark.parametrize("query", ["limit=10000", "limit=0", "cursor=junk"])
def test_bad_page_requests_are_422(alice: TestClient, query: str) -> None:
    assert alice.get(f"/quests?{query}").status_code == 422
    assert alice.get(f"/ledger/transactions?{query}").status_code == 422
