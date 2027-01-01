from uuid import uuid4

from fastapi.testclient import TestClient

from questbank.verification.appeals import AppealRow
from tests.verification.conftest import FAR_AWAY
from tests.verification.test_photo_check import (
    SCREEN,
    Checker,
    checker,  # noqa: F401  (a fixture)
)


def test_claude_was_wrong(checker: Checker, bob: TestClient) -> None:  # noqa: F811
    checker.judge.answer = SCREEN
    row = checker.work(checker.send())
    url = f"/verifications/{row.id}/appeal"
    assert bob.post(url).status_code == 404
    assert checker.gym.client.post(url).json() == {"left_this_month": 2}
    assert checker.gym.status == "completed"
    again = checker.gym.client.post(url)
    assert again.json()["error"]["code"] == "cannot_appeal"


def test_a_distance_cant_be_appealed(checker: Checker) -> None:  # noqa: F811
    gym = checker.gym
    sent = gym.send(gym.ask().json(), FAR_AWAY).json()
    assert sent["can_appeal"] is False
    refused = gym.client.post(f"/verifications/{sent['id']}/appeal")
    assert refused.json()["error"]["code"] == "cannot_appeal"


def test_three_a_month(checker: Checker) -> None:  # noqa: F811
    checker.judge.answer = SCREEN
    earlier = [checker.work(checker.send()) for _ in range(3)]
    checker.db.add_all(
        AppealRow(verification_id=row.id, created_at=checker.sent_at) for row in earlier
    )
    row = checker.work(checker.send())
    refused = checker.gym.client.post(f"/verifications/{row.id}/appeal")
    assert refused.json()["error"]["code"] == "no_appeals_left"


def test_logged_out_is_a_401(client: TestClient) -> None:
    assert client.post(f"/verifications/{uuid4()}/appeal").status_code == 401
