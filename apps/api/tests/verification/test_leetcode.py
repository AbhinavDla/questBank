from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from questbank.identity.service import utc_now
from questbank.main import app
from questbank.quests.models import OccurrenceRow
from questbank.quests.settlement import settle_days
from questbank.verification.leetcode import (
    HttpLeetCodeClient,
    LeetCodeClient,
    LeetCodeUnavailable,
    Solved,
    get_leetcode,
    solved_on,
)
from questbank.verification.leetcode_check import check_open_tasks
from questbank.verification.models import VerificationRow
from questbank.wiring import build_bus

LATE = datetime(2027, 1, 5, 7, 30, tzinfo=UTC)  # 11:30 PM Monday in LA


def test_it_counts_for_the_users_own_day() -> None:
    late = [Solved("two-sum", LATE)]
    assert len(solved_on(late, date(2027, 1, 4), "America/Los_Angeles")) == 1
    assert len(solved_on(late, date(2027, 1, 5), "America/Los_Angeles")) == 0


def test_the_same_problem_twice_counts_once() -> None:
    again = Solved("two-sum", LATE + timedelta(minutes=5))
    assert len(solved_on([Solved("two-sum", LATE), again], LATE.date(), "UTC")) == 1


def answering(status: int, body: object) -> HttpLeetCodeClient:
    reply = httpx2.MockTransport(lambda _: httpx2.Response(status, json=body))
    return HttpLeetCodeClient(httpx2.Client(transport=reply))


def test_reads_a_recorded_answer() -> None:
    row = {"titleSlug": "two-sum", "timestamp": "1799134200"}
    client = answering(200, {"data": {"recentAcSubmissionList": [row]}})
    assert client.recent_solved("dave") == [Solved("two-sum", LATE)]


@pytest.mark.parametrize(
    ("status", "body"),
    [(500, {}), (200, {"data": {"recentAcSubmissionList": None}}), (200, [])],
)
def test_a_changed_answer_is_an_outage_not_a_crash(status: int, body: object) -> None:
    with pytest.raises(LeetCodeUnavailable):
        answering(status, body).recent_solved("dave")


def use(leetcode: LeetCodeClient) -> None:
    app.dependency_overrides[get_leetcode] = lambda: leetcode


def test_a_username_is_checked_when_its_saved(
    alice: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    save = {"leetcode_username": "dvae"}
    for answer, status in (
        ({"data": {"matchedUser": None}}, 422),
        ({"data": {"matchedUser": {"username": "dvae"}}}, 200),
    ):
        monkeypatch.setitem(
            app.dependency_overrides, get_leetcode, partial(answering, 200, answer)
        )
        assert alice.patch("/me", json=save).status_code == status
    use(answering(500, {}))
    other = {"leetcode_username": "other"}
    assert alice.patch("/me", json=other).status_code == 200  # not their fault


class FakeLeetCode:
    def exists(self, username: str) -> bool:
        return True

    def __init__(self) -> None:
        self.solved: list[Solved] = []
        self.down = False

    def recent_solved(self, username: str) -> list[Solved]:
        if self.down:
            raise LeetCodeUnavailable()
        return self.solved


class Solver:
    """Alice, who wants to solve one problem a day."""

    def __init__(self, client: TestClient, db: Session, leetcode: FakeLeetCode) -> None:
        self.client, self.db, self.leetcode = client, db, leetcode
        quest = {"title": "LeetCode", "days_of_week": [*range(1, 8)]}
        assert client.post("/quests", json=quest).status_code == 201
        self.id = client.get("/today").json()["occurrences"][0]["id"]
        self.url = f"/occurrences/{self.id}/leetcode"

    def save_username(self) -> None:
        body = {"leetcode_username": "alice_codes"}
        assert self.client.patch("/me", json=body).status_code == 200

    def work(self, hours: int = 0) -> OccurrenceRow:
        """The worker's turn."""
        now = utc_now() + timedelta(hours=hours)
        sessions = sessionmaker(
            self.db.connection(), join_transaction_mode="create_savepoint"
        )
        check_open_tasks(sessions, self.leetcode, build_bus, now)
        settle_days(sessions, build_bus, now)
        self.db.expire_all()
        return self.db.scalars(
            select(OccurrenceRow).where(OccurrenceRow.id == self.id)
        ).one()


@pytest.fixture
def solver(alice: TestClient, session: Session) -> Solver:
    leetcode = FakeLeetCode()
    app.dependency_overrides[get_leetcode] = lambda: leetcode
    return Solver(alice, session, leetcode)


def test_tap_to_verify(solver: Solver) -> None:
    first = solver.client.post(solver.url)
    assert first.json()["error"]["code"] == "no_leetcode_username"
    solver.save_username()
    nothing_yet = solver.client.post(solver.url)
    assert nothing_yet.status_code == 422
    assert nothing_yet.json()["error"]["message"] == "0 of 1 done today"

    solver.leetcode.solved = [Solved("two-sum", utc_now())]
    assert solver.client.post(solver.url).json()["status"] == "completed"


def test_the_worker_finds_it_without_a_tap(solver: Solver) -> None:
    solver.save_username()
    assert solver.work().status == "pending"
    solver.leetcode.solved = [Solved("two-sum", utc_now())]
    assert solver.work().status == "completed"


def test_their_outage_doesnt_cost_the_day(solver: Solver) -> None:
    solver.save_username()
    solver.leetcode.down = True
    assert solver.client.post(solver.url).status_code == 503

    two_days_ago = utc_now() - timedelta(days=2)  # a day that settlement would close
    today = solver.db.get_one(OccurrenceRow, UUID(solver.id)).local_date
    solver.db.execute(
        update(OccurrenceRow)
        .where(OccurrenceRow.id == solver.id)
        .values(local_date=today - timedelta(days=2))
    )
    solver.db.expire_all()
    assert solver.work().status == "pending"
    assert solver.work().status == "pending"  # one open check, however often we ask
    held = solver.db.scalars(select(VerificationRow.status)).all()
    assert held == ["pending_review"]

    solver.leetcode.down = False
    solver.leetcode.solved = [Solved("two-sum", two_days_ago)]
    assert solver.work().status == "completed"


def test_not_mine_and_logged_out(
    solver: Solver, bob: TestClient, client: TestClient
) -> None:
    bob.patch("/me", json={"leetcode_username": "bob"})
    assert bob.post(solver.url).status_code == 404
    client.cookies.clear()
    assert client.post(f"/occurrences/{uuid4()}/leetcode").status_code == 401
