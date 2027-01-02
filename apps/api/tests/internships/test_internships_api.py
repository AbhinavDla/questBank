from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response


class Search:
    def __init__(self, client: TestClient) -> None:
        self.client = client
        quest = {"title": "Apply to 2 internships", "days_of_week": [*range(1, 8)]}
        client.post("/quests", json=quest)
        self.id = client.get("/today").json()["occurrences"][0]["id"]
        self.url = f"/occurrences/{self.id}/applications"

    def log(self, number: int = 1, **change: str) -> Response:
        link = f"https://jobs.example.com/{number}"
        entry = {"company": "Stripe", "role": "SWE Intern", "url": link, **change}
        return self.client.post(self.url, json=entry)

    def helper(self) -> dict[str, Any]:
        return dict(self.client.get(f"/occurrences/{self.id}/helper").json())


@pytest.fixture
def search(alice: TestClient) -> Search:
    return Search(alice)


def test_the_target_completes_the_task(search: Search) -> None:
    first = search.log(1).json()
    assert (first["count"], first["target"], first["done"]) == (1, 2, False)
    assert search.log(2).json()["done"] is True
    today = search.client.get("/today").json()["occurrences"][0]
    assert (today["status"], today["completed_via"]) == ("completed", "application_log")
    assert search.log(3).json()["count"] == 3  # more is fine


def test_the_same_link_counts_once_a_day(search: Search) -> None:
    search.log(1)
    again = search.log(1, url="https://JOBS.example.com/1/?utm_source=mail")
    assert again.json()["error"]["code"] == "duplicate_application"
    assert search.helper()["count"] == 1


def test_a_bad_link_says_what_to_do(search: Search) -> None:
    response = search.log(url="stripe")
    assert response.status_code == 422
    assert "Paste the job posting link" in response.text


def test_deleting_takes_nothing_back(search: Search) -> None:
    search.log(1)
    line = search.log(2).json()["applications"][0]
    assert search.client.delete(f"/applications/{line['id']}").status_code == 204
    view = search.helper()
    assert (view["count"], view["done"]) == (1, True)
    assert search.client.delete(f"/applications/{line['id']}").status_code == 404
    assert search.log(2).status_code == 201  # after a mistake, add it again


def test_the_pipeline(search: Search) -> None:
    line = search.log(1).json()["applications"][0]
    url = f"/applications/{line['id']}"
    changed = search.client.patch(url, json={"status": "interview"})
    assert changed.json()["status"] == "interview"
    assert search.client.patch(url, json={"status": "hired"}).status_code == 422
    (mine,) = search.client.get("/me/applications").json()
    assert mine["status"] == "interview"


def test_not_mine_and_logged_out(
    search: Search, bob: TestClient, client: TestClient
) -> None:
    line = search.log(1).json()["applications"][0]
    url = f"/applications/{line['id']}"
    entry = {"company": "X", "role": "Y", "url": "https://jobs.example.com/9"}
    for response in (
        bob.post(search.url, json=entry),
        bob.patch(url, json={"status": "offer"}),
        bob.delete(url),
    ):
        assert response.status_code == 404
    assert bob.get("/me/applications").json() == []
    client.cookies.clear()
    for response in (
        client.post(search.url, json=entry),
        client.patch(url, json={"status": "offer"}),
        client.delete(url),
        client.get("/me/applications"),
    ):
        assert response.status_code == 401


def test_what_makes_it_solid(search: Search) -> None:
    line = search.log(1).json()["applications"][0]
    assert (line["resume_tailored"], line["follow_up_on"]) == (False, None)
    url = f"/applications/{line['id']}"
    ticked = {"resume_tailored": True, "follow_up_on": "2027-01-20"}
    search.client.patch(url, json=ticked)
    moved = search.client.patch(url, json={"status": "interview"}).json()
    assert (moved["status"], moved["resume_tailored"]) == ("interview", True)
    assert moved["follow_up_on"] == "2027-01-20"
    assert search.client.patch(url, json={"follow_up_on": None}).json() == {
        **moved,
        "follow_up_on": None,
    }
