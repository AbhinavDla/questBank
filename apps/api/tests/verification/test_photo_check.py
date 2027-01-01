from datetime import timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from questbank.ai import ClaudeUnavailable
from questbank.identity.service import utc_now
from questbank.jobs.queue import JobRow
from questbank.main import app
from questbank.quests.models import OccurrenceRow
from questbank.quests.settlement import settle_days
from questbank.verification.models import VerificationRow
from questbank.verification.photo import (
    Challenge,
    MealVerdict,
    PhotoVerdict,
    PhotoVerifier,
)
from questbank.verification.photo_check import check_photo, tidy_photos
from questbank.verification.router import ask_claude
from questbank.verification.storage import LocalDiskStorage
from questbank.wiring import build_bus
from tests.verification.conftest import Gym

GOOD = PhotoVerdict(
    same_place=True,
    code_visible=True,
    instruction_followed=True,
    looks_like_a_screen_or_print=False,
    confidence=0.95,
    reason="Same door",
)
MEAL = MealVerdict(
    home_cooked_meal=True,
    code_visible=True,
    instruction_followed=True,
    looks_like_a_screen_or_print=False,
    confidence=0.95,
    reason="Soup",
)
SCREEN = GOOD.model_copy(update={"looks_like_a_screen_or_print": True})


class FakeJudge:
    def __init__(self, answer: PhotoVerdict | None) -> None:
        self.answer, self.calls = answer, 0
        self.meal = MEAL

    def judge(
        self, reference: bytes, photo: bytes, challenge: Challenge
    ) -> PhotoVerdict:
        self.calls += 1
        if self.answer is None:
            raise ClaudeUnavailable("down")
        return self.answer

    def judge_meal(self, photo: bytes, challenge: Challenge) -> MealVerdict:
        self.calls += 1
        return self.meal


class Checker:
    """Sends photos, and plays the worker."""

    def __init__(self, gym: Gym, db: Session, storage: LocalDiskStorage) -> None:
        self.gym, self.db, self.storage = gym, db, storage
        self.judge = FakeJudge(GOOD)
        self.sent_at = utc_now()
        gym.calibrate()

    def sessions(self) -> sessionmaker[Session]:
        bind = self.db.connection()
        return sessionmaker(bind, join_transaction_mode="create_savepoint")

    def send(self) -> UUID:
        response = self.gym.send(self.gym.ask().json())
        assert response.status_code == 202
        assert response.json()["status"] == "checking"
        return UUID(response.json()["id"])

    def work(self, sent: UUID, minutes: int = 0) -> VerificationRow:
        now = self.sent_at + timedelta(minutes=minutes)
        verifier = PhotoVerifier(self.judge)
        check_photo(self.sessions(), self.storage, verifier, build_bus, sent, now)
        self.db.expire_all()
        return self.db.get_one(VerificationRow, sent)

    def jobs(self) -> int:
        query = select(func.count()).where(JobRow.kind == "check_photo")
        return self.db.scalar(query) or 0


@pytest.fixture
def checker(gym: Gym, session: Session, storage: LocalDiskStorage) -> Checker:
    app.dependency_overrides[ask_claude] = lambda: True
    return Checker(gym, session, storage)


def test_the_answer_comes_later(checker: Checker) -> None:
    sent = checker.send()
    assert checker.jobs() == 1
    assert checker.gym.status == "pending"
    assert checker.work(sent).status == "accepted"
    assert checker.gym.status == "completed"


def test_the_same_job_twice_asks_and_pays_once(checker: Checker) -> None:
    sent = checker.send()
    checker.work(sent)
    checker.work(sent)
    assert checker.judge.calls == 1


def test_a_photo_of_a_screen(checker: Checker) -> None:
    checker.judge.answer = SCREEN
    row = checker.work(checker.send())
    assert (row.status, row.reasons) == ("rejected", ["Take a live photo"])
    assert checker.gym.status == "pending"


def test_claude_is_down_for_ten_minutes(checker: Checker) -> None:
    sent = checker.send()
    checker.judge.answer = None
    assert checker.work(sent).status == "pending_review"
    assert checker.jobs() == 2  # it tries again by itself
    checker.judge.answer = GOOD
    assert checker.work(sent, minutes=10).status == "accepted"


def test_claude_is_down_for_an_hour(checker: Checker) -> None:
    sent = checker.send()
    checker.judge.answer = None
    row = checker.work(sent, minutes=61)
    assert row.status == "accepted"
    assert row.reasons == ["Nobody could look at the photo, so it counts"]
    assert checker.gym.status == "completed"


def test_settlement_waits_for_an_open_check(checker: Checker) -> None:
    sent = checker.send()
    yesterday = utc_now().date() - timedelta(days=1)
    row = checker.db.get_one(VerificationRow, sent)
    checker.db.execute(
        update(OccurrenceRow)
        .where(OccurrenceRow.id == row.occurrence_id)
        .values(local_date=yesterday - timedelta(days=1))
    )
    occurrence = checker.db.get_one(OccurrenceRow, row.occurrence_id)
    settle_days(checker.sessions(), build_bus, utc_now())
    checker.db.refresh(occurrence)
    assert occurrence.status == "pending"
    settle_days(checker.sessions(), build_bus, utc_now() + timedelta(hours=25))
    checker.db.refresh(occurrence)
    assert occurrence.status == "missed"  # nobody waits forever


def test_old_photos_are_deleted_and_lost_checks_return(
    checker: Checker, client: TestClient
) -> None:
    sent = checker.send()
    tidy_photos(checker.sessions(), checker.storage, utc_now() + timedelta(hours=2))
    assert checker.jobs() == 2
    row = checker.work(sent)
    key = row.photo_key
    assert key and checker.storage.load(key)
    tidy_photos(checker.sessions(), checker.storage, utc_now() + timedelta(days=31))
    checker.db.expire_all()
    assert checker.db.get_one(VerificationRow, sent).photo_key is None
    with pytest.raises(FileNotFoundError):
        checker.storage.load(key)


@pytest.fixture
def dinner(checker: Checker) -> Checker:
    """The same flow, with a meal: no reference photo, and no position."""
    url = f"/quests/{checker.gym.quest_id}"
    checker.gym.client.patch(url, json={"verification_method": "meal_photo"})
    return checker


def send_meal(dinner: Checker) -> UUID:
    code = dinner.gym.ask()
    assert code.status_code == 201, code.text
    response = dinner.gym.send(code.json(), place={})
    assert response.status_code == 202, response.text
    return UUID(response.json()["id"])


def test_a_meal_needs_no_place(dinner: Checker) -> None:
    sent = send_meal(dinner)
    assert dinner.work(sent).status == "accepted"
    assert dinner.gym.status == "completed"


def test_delivery_is_not_cooking(dinner: Checker) -> None:
    dinner.judge.meal = MEAL.model_copy(update={"home_cooked_meal": False})
    row = dinner.work(send_meal(dinner))
    assert row.reasons == ["This doesn't look like a home-cooked meal"]
    assert dinner.gym.status == "pending"


def test_a_place_photo_needs_a_position(checker: Checker) -> None:
    response = checker.gym.send(checker.gym.ask().json(), place={})
    assert response.json()["error"]["code"] == "no_position"
