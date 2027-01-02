from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from questbank.check_ledger import problems
from questbank.db import Base
from questbank.identity.models import UserRow
from questbank.identity.service import utc_now
from questbank.jobs.queue import JobRow
from questbank.ledger.models import PledgeRow
from questbank.ledger.unlock import UnlockRow
from questbank.privacy.rules import NOBODYS, RULES
from questbank.quests.domain import local_day
from questbank.quests.models import OccurrenceRow, QuestRow
from questbank.verification.photo_check import delete_photos
from questbank.verification.storage import LocalDiskStorage
from tests.helpers import register
from tests.verification.conftest import Gym, storage  # noqa: F401  (a fixture)

PASSWORD = {"password": "correct horse battery"}
EVERY_DAY = [*range(1, 8)]
TODAY = local_day(utc_now(), "America/Los_Angeles")
# Typed in everywhere a person can type, so it's easy to search for later
SECRET = "zebra"


def post(client: TestClient, path: str, **body: Any) -> Any:
    headers = {"Idempotency-Key": f"{path}-1"}
    response = client.post(path, json=body, headers=headers)
    assert response.is_success, f"{path}: {response.text}"
    return response.json() if response.content else None


def live_a_little(client: TestClient, db: Session) -> None:
    """One of everything."""
    gym = Gym(client)
    gym.calibrate()
    task = gym.occurrence_id
    assert gym.send(gym.ask().json()).is_success
    client.patch(f"/occurrences/{task}", json={"focus_note": f"{SECRET} day"})
    mine = post(
        client, "/exercises", name=f"{SECRET} squat", muscle="legs", equipment="barbell"
    )
    post(client, f"/occurrences/{task}/sets", exercise_id=mine["id"], reps=5, weight=9)

    reading = post(client, "/quests", title=f"{SECRET} diary", days_of_week=EVERY_DAY)
    post(client, "/wallet/deposits", amount_cents=700)
    ends = TODAY + timedelta(days=6)
    pledge = post(
        client,
        "/pledges",
        money_cents=700,
        starts_on=str(TODAY),
        ends_on=str(ends),
        quest_ids=[reading["id"]],
        honor_ok=True,
    )
    cards = client.get("/today").json()["occurrences"]
    diary = next(c["id"] for c in cards if c["quest_id"] == reading["id"])
    post(client, f"/occurrences/{diary}/honor", sentence=f"I wrote about a {SECRET}")
    db.add(
        UnlockRow(
            pledge_id=UUID(pledge["id"]),
            reason=f"My {SECRET} is ill",
            cooldown_ends_at=utc_now(),
        )
    )
    post(client, "/groups", name=f"{SECRET} club")
    client.patch("/me", json={"leetcode_username": SECRET, "display_name": SECRET})
    db.flush()


def end_pledges(db: Session) -> None:
    db.execute(update(PledgeRow).values(status="completed"))
    db.expire_all()


def places_with(db: Session, word: str) -> list[str]:
    """Every table that still has the word in any column."""
    found = []
    for table in Base.metadata.sorted_tables:
        query = text(f'SELECT count(*) FROM "{table.name}" t WHERE t::text ILIKE :w')
        if db.scalar(query, {"w": f"%{word}%"}):
            found.append(table.name)
    return found


def test_every_table_has_a_rule() -> None:
    """Did you add a table? Say in privacy/rules.py what happens to its rows."""
    assert set(Base.metadata.tables) == set(RULES) | NOBODYS


def test_export_has_the_facts_and_no_secrets(
    alice: TestClient,
    bob: TestClient,
    session: Session,
    storage: LocalDiskStorage,  # noqa: F811
) -> None:
    live_a_little(alice, session)
    post(bob, "/quests", title="Bob's business", days_of_week=EVERY_DAY)
    response = alice.get("/me/export")
    assert "attachment" in response.headers["Content-Disposition"]
    found = response.json()
    assert found["users"][0]["email"] == "alice@example.com"
    for table in ("quests", "ledger_entries", "workout_sets", "verifications"):
        assert found[table], table
    assert "Bob" not in response.text
    hashed = session.scalars(select(UserRow.password_hash)).all()
    assert not any(secret and secret in response.text for secret in hashed)


def test_deleting_removes_the_person_and_keeps_the_books(
    alice: TestClient,
    session: Session,
    storage: LocalDiskStorage,  # noqa: F811
) -> None:
    live_a_little(alice, session)
    end_pledges(session)
    assert len(places_with(session, SECRET)) >= 7  # the search does find things
    photos = [p for p in storage._root.rglob("*") if p.is_file()]
    assert len(photos) == 2

    assert alice.post("/me/delete", json=PASSWORD).status_code == 204
    session.expire_all()
    assert places_with(session, SECRET) == []
    assert places_with(session, "alice") == []
    assert problems(session) == []
    assert session.scalars(select(OccurrenceRow.status)).all() == ["completed"] * 2
    assert all(q.archived_at for q in session.scalars(select(QuestRow)))
    assert alice.get("/me").status_code == 401

    job = session.scalars(select(JobRow).where(JobRow.kind == "delete_photos")).one()
    delete_photos(storage, job.payload["keys"])
    assert not any(p.exists() for p in photos)


def test_the_email_is_free_again(alice: TestClient) -> None:
    alice.post("/me/delete", json=PASSWORD)
    login = alice.post("/auth/login", json={"email": "alice@example.com", **PASSWORD})
    assert login.status_code == 401
    register(alice, "alice@example.com", "Alice")
    assert alice.get("/quests").json()["items"] == []


def test_a_group_gets_a_new_owner(alice: TestClient, bob: TestClient) -> None:
    group = post(alice, "/groups", name="Study Squad")
    post(bob, "/groups/join", code=group["invite_code"])
    alice.post("/me/delete", json=PASSWORD)
    members = bob.get(f"/groups/{group['id']}").json()["members"]
    assert [(m["display_name"], m["is_owner"]) for m in members] == [("Bob", True)]


def test_a_running_pledge_comes_first(
    alice: TestClient,
    session: Session,
    storage: LocalDiskStorage,  # noqa: F811
) -> None:
    live_a_little(alice, session)
    refused = alice.post("/me/delete", json=PASSWORD)
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "active_pledge"
    assert SECRET in alice.get("/quests").text  # nothing is half deleted


def test_the_password_is_needed_and_guesses_are_limited(alice: TestClient) -> None:
    guess = {"password": "not the password"}
    answers = [alice.post("/me/delete", json=guess).status_code for _ in range(6)]
    assert answers == [403] * 5 + [429]
    assert alice.get("/me").status_code == 200


@pytest.mark.parametrize(
    ("method", "path"), [("GET", "/me/export"), ("POST", "/me/delete")]
)
def test_needs_login(client: TestClient, method: str, path: str) -> None:
    body = PASSWORD if method == "POST" else None
    assert client.request(method, path, json=body).status_code == 401
