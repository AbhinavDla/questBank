from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from questbank.cache import InMemoryCache, get_cache
from questbank.identity.models import UserRow
from questbank.jobs.queue import JobRow
from questbank.ledger.models import PledgeRow
from questbank.ledger.unlock import UnlockRow
from questbank.main import app
from questbank.quests.models import MakeupRow, OccurrenceRow, QuestRow
from questbank.social.feed import update_feed
from questbank.social.models import MembershipRow
from questbank.social.service import LEADERBOARD
from tests.helpers import register

ALL = {"share_completion": True, "share_titles": True, "share_lifts": True}
COMPLETION = {**ALL, "share_titles": False, "share_lifts": False}


class Squad:
    """Alice owns it. Bob is a member."""

    def __init__(self, alice: TestClient, bob: TestClient) -> None:
        self.alice, self.bob = alice, bob
        group = alice.post("/groups", json={"name": "Study Squad"}).json()
        self.code, self.url = group["invite_code"], f"/groups/{group['id']}"
        self.id = UUID(group["id"])
        assert bob.post("/groups/join", json={"code": self.code}).status_code == 200
        self.alice_id, self.bob_id = (c.get("/me").json()["id"] for c in (alice, bob))

    def member(self, user_id: str) -> str:
        return f"{self.url}/members/{user_id}"


@pytest.fixture
def squad(alice: TestClient, bob: TestClient) -> Squad:
    return Squad(alice, bob)


@pytest.fixture
def stranger(client: TestClient) -> TestClient:
    other = TestClient(app, base_url="https://testserver")
    return register(other, "eve@example.com", "Eve")


def test_create_and_join(squad: Squad) -> None:
    squad.bob.post("/groups/join", json={"code": squad.code})  # twice is fine
    group = squad.bob.get(squad.url).json()
    assert [(m["display_name"], m["is_owner"]) for m in group["members"]] == [
        ("Alice", True),
        ("Bob", False),
    ]
    assert group["me"] == dict.fromkeys(ALL, False)  # private until you say so
    assert [g["name"] for g in squad.bob.get("/groups").json()] == ["Study Squad"]


# --- Who may do what: every route, as everybody ---------------------------

ROUTES: list[tuple[str, str, Any, int, int]] = [
    # method, path, body, owner, member. Strangers get 404, logged out is 401
    ("GET", "", None, 200, 200),
    ("GET", "/leaderboard", None, 200, 200),
    ("GET", "/lifts", None, 200, 200),
    ("GET", "/feed", None, 200, 200),
    ("PUT", "/me", ALL, 200, 200),
    ("POST", "/invite", None, 200, 403),
    ("DELETE", "", None, 204, 403),
]


@pytest.mark.parametrize(("method", "path", "body", "owner", "member"), ROUTES)
def test_who_may_do_what(
    squad: Squad,
    stranger: TestClient,
    method: str,
    path: str,
    body: Any,
    owner: int,
    member: int,
) -> None:
    def status(client: TestClient) -> int:
        return client.request(method, squad.url + path, json=body).status_code

    logged_out = TestClient(app, base_url="https://testserver")
    assert status(logged_out) == 401
    assert status(stranger) == 404
    assert status(squad.bob) == member
    assert status(squad.alice) == owner


def test_logged_out(client: TestClient) -> None:
    assert client.get("/groups").status_code == 401
    assert client.post("/groups", json={"name": "X"}).status_code == 401
    assert client.post("/groups/join", json={"code": "X"}).status_code == 401
    assert client.delete(f"/groups/{uuid4()}/members/{uuid4()}").status_code == 401


def test_only_the_owner_removes_others(squad: Squad, stranger: TestClient) -> None:
    assert stranger.delete(squad.member(squad.bob_id)).status_code == 404
    assert squad.bob.delete(squad.member(squad.alice_id)).status_code == 403
    assert squad.alice.delete(squad.member(str(uuid4()))).status_code == 404
    assert squad.alice.delete(squad.member(squad.bob_id)).status_code == 204
    assert squad.bob.get(squad.url).status_code == 404


def test_when_the_owner_leaves_the_oldest_member_takes_over(squad: Squad) -> None:
    squad.alice.delete(squad.member(squad.alice_id))
    assert squad.bob.get(squad.url).json()["is_mine"] is True
    squad.bob.delete(squad.member(squad.bob_id))
    response = squad.alice.post("/groups/join", json={"code": squad.code})
    assert response.status_code == 404  # empty, so it's gone


def test_a_new_invite_ends_the_old_one(squad: Squad, stranger: TestClient) -> None:
    fresh = squad.alice.post(f"{squad.url}/invite").json()["invite_code"]
    old = stranger.post("/groups/join", json={"code": squad.code})
    assert (old.status_code, old.json()["error"]["code"]) == (404, "invite_expired")
    assert stranger.post("/groups/join", json={"code": fresh}).status_code == 200


def test_a_full_group(squad: Squad, stranger: TestClient, session: Session) -> None:
    for n in range(18):
        user = UserRow(
            id=uuid4(),
            email=f"{n}@example.com",
            password_hash="x",
            display_name=str(n),
            timezone="UTC",
        )
        session.add(user)
        session.flush()
        session.add(MembershipRow(group_id=squad.id, user_id=user.id))
    session.commit()
    response = stranger.post("/groups/join", json={"code": squad.code})
    assert response.json()["error"]["code"] == "group_full"


# --- The board ------------------------------------------------------------

MONDAY = date(2027, 1, 11)


class Board:
    """People with made-up weeks, straight into the tables."""

    def __init__(self, squad: Squad, db: Session) -> None:
        self.squad, self.db = squad, db

    def add(self, name: str, statuses: str, share: bool = True) -> list[OccurrenceRow]:
        """One letter per day from Monday: d(one), m(issed), p(ending), f(rozen)"""
        words = {"d": "completed", "m": "missed", "p": "pending", "f": "frozen"}
        user = UserRow(
            id=uuid4(),
            email=f"{name.lower()}@example.com",
            password_hash="x",
            display_name=name,
            timezone="UTC",
        )
        quest = QuestRow(
            id=uuid4(),
            user_id=user.id,
            title="Run",
            days_of_week=[1],
            task_type="general",
            verification_method="honor",
        )
        member = MembershipRow(
            group_id=self.squad.id, user_id=user.id, share_completion=share
        )
        for row in (user, member, quest):
            self.db.add(row)
            self.db.flush()
        days = [
            OccurrenceRow(
                id=uuid4(),
                quest_id=quest.id,
                local_date=MONDAY + timedelta(days=n),
                status=words[letter],
            )
            for n, letter in enumerate(statuses)
        ]
        self.db.add_all(days)
        self.db.flush()
        return days

    def rows(self) -> list[tuple[Any, ...]]:
        week = {"monday": MONDAY, "sunday": MONDAY + timedelta(days=6)}
        found = self.db.execute(LEADERBOARD, {"group_id": self.squad.id, **week})
        return [(r.place, r.display_name, r.percent, r.streak) for r in found]


@pytest.fixture
def board(squad: Squad, session: Session) -> Board:
    return Board(squad, session)


def test_the_streak_decides_between_equals(board: Board) -> None:
    board.add("Ana", "dddm")  # 75%, and the streak is broken
    board.add("Ben", "mddd")
    board.add("Cleo", "ddddf")
    assert board.rows() == [(1, "Cleo", 100, 4), (2, "Ben", 75, 3), (3, "Ana", 75, 0)]


def test_real_equals_share_a_place(board: Board) -> None:
    for name in ("Ana", "Ben"):
        board.add(name, "dd")
    board.add("Cleo", "dm")
    assert [row[0] for row in board.rows()] == [1, 1, 3]


def test_who_is_not_there(board: Board) -> None:
    board.add("Dan", "ddddddd", share=False)
    board.add("Eve", "pf")  # nothing decided yet, and 0 of 0 isn't 100%
    assert board.rows() == []


def test_a_makeup_counts_like_on_the_progress_page(
    board: Board, session: Session
) -> None:
    for name, status in (("Ana", "done"), ("Ben", "forgiven"), ("Cleo", "failed")):
        missed = board.add(name, "dm")[1]
        due = missed.local_date + timedelta(days=1)
        session.add(
            MakeupRow(missed_occurrence_id=missed.id, due_date=due, status=status)
        )
    session.flush()
    assert {row[1]: row[2] for row in board.rows()} == {
        "Ana": 100,
        "Ben": 100,
        "Cleo": 50,
    }


def task(client: TestClient, title: str) -> str:
    client.post("/quests", json={"title": title, "days_of_week": [*range(1, 8)]})
    cards = client.get("/today").json()["occurrences"]
    return str(next(c["id"] for c in cards if c["title"] == title))


def test_turning_it_off_works_at_once(squad: Squad) -> None:
    cache = InMemoryCache()
    app.dependency_overrides[get_cache] = lambda: cache
    done = task(squad.bob, "Meditate")
    squad.bob.put(f"{squad.url}/me", json=COMPLETION)
    squad.bob.post(f"/occurrences/{done}/honor", json={"sentence": "Ten minutes"})
    board = f"{squad.url}/leaderboard"
    assert [p["display_name"] for p in squad.alice.get(board).json()] == ["Bob"]
    squad.bob.put(f"{squad.url}/me", json={**COMPLETION, "share_completion": False})
    assert squad.alice.get(board).json() == []


# --- Lifts and the feed ---------------------------------------------------


def test_lifts_have_their_own_switch(squad: Squad) -> None:
    gym = task(squad.bob, "Gym")
    (bench,) = squad.bob.get("/exercises", params={"q": "Bench press"}).json()[:1]
    lift = {"exercise_id": bench["id"], "weight": 80, "reps": 5}
    squad.bob.post(f"/occurrences/{gym}/sets", json=lift)
    squad.bob.put(f"{squad.url}/me", json=COMPLETION)
    hidden = squad.alice.get(f"{squad.url}/lifts").json()
    assert (hidden["lifts"], hidden["private"]) == ([], ["Alice", "Bob"])

    squad.bob.put(f"{squad.url}/me", json=ALL)
    squad.alice.patch("/me", json={"units": "lb"})
    shown = squad.alice.get(f"{squad.url}/lifts").json()
    (best,) = shown["lifts"]
    assert (best["display_name"], best["weight"], best["reps"]) == ("Bob", 176.4, 5)
    assert shown["private"] == ["Alice"]


def test_a_finished_task_reaches_the_group(squad: Squad, session: Session) -> None:
    squad.bob.put(f"{squad.url}/me", json=COMPLETION)
    first = task(squad.bob, "Therapy homework")
    task(squad.bob, "Read")
    squad.bob.post(
        f"/occurrences/{first}/honor", json={"sentence": "All of it, at home"}
    )
    payload = session.scalars(select(JobRow.payload).where(JobRow.kind == "feed")).one()
    for _ in range(2):  # a job can run twice
        update_feed(
            session, UUID(payload["user_id"]), date.fromisoformat(payload["day"])
        )
    (line,) = squad.alice.get(f"{squad.url}/feed").json()
    assert (line["display_name"], line["done"], line["due"]) == ("Bob", 1, 2)
    assert line["titles"] is None  # nobody's business, until Bob says so
    squad.bob.put(f"{squad.url}/me", json=ALL)
    (line,) = squad.alice.get(f"{squad.url}/feed").json()
    assert line["titles"] == ["Therapy homework"]


def test_nobody_ever_sees_money(squad: Squad, session: Session) -> None:
    session.execute(update(MembershipRow).values(share_completion=True))
    headers = {"Idempotency-Key": "deposit-0001"}
    squad.bob.post("/wallet/deposits", json={"amount_cents": 7777}, headers=headers)
    for path in ("", "/leaderboard", "/lifts", "/feed"):
        body = squad.alice.get(squad.url + path).text
        assert "7777" not in body
        assert "cents" not in body


def test_deleting_a_group_takes_everything_with_it(
    squad: Squad, session: Session
) -> None:
    squad.alice.delete(squad.url)
    left = session.scalar(text("SELECT count(*) FROM memberships"))
    assert left == 0


def test_giving_up_a_pledge_reaches_the_group(squad: Squad, session: Session) -> None:
    now = datetime.now(UTC)
    pledge = PledgeRow(
        user_id=UUID(squad.bob_id),
        money_cents=7000,
        starts_on=now.date(),
        ends_on=now.date() + timedelta(days=6),
        status="unlocked_early",
    )
    session.add(pledge)
    session.flush()
    unlock = UnlockRow(
        pledge_id=pledge.id,
        reason="Lost my job",
        state="completed",
        cooldown_ends_at=now,
        completed_at=now + timedelta(minutes=1),
    )
    session.add(unlock)
    session.commit()
    assert squad.alice.get(f"{squad.url}/feed").json() == []  # Bob shows nothing yet
    squad.bob.put(f"{squad.url}/me", json=COMPLETION)
    shown = squad.alice.get(f"{squad.url}/feed")
    (line,) = shown.json()
    assert (line["display_name"], line["unlocked_early"]) == ("Bob", True)
    assert "job" not in shown.text and "7000" not in shown.text
