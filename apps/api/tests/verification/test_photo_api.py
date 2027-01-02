from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from questbank.identity.service import utc_now
from questbank.verification.models import CalibrationRow, ChallengeRow
from questbank.verification.storage import LocalDiskStorage
from tests.verification.conftest import FAR_AWAY, GYM, Gym, jpeg


def test_a_photo_at_the_right_place_completes_the_task(gym: Gym) -> None:
    assert gym.ask().json()["error"]["code"] == "not_calibrated"
    assert gym.calibrate().status_code == 201
    challenge = gym.ask().json()
    assert 110 <= challenge["expires_in_seconds"] <= 120

    sent = gym.send(challenge)
    assert sent.status_code == 202
    assert gym.status == "completed"
    assert gym.ask().json()["error"]["code"] == "already_completed"


def test_two_kilometres_away_says_so(gym: Gym) -> None:
    gym.calibrate()
    sent = gym.send(gym.ask().json(), FAR_AWAY).json()
    assert sent["status"] == "rejected"
    assert sent["reasons"] == ["You're not at your calibrated spot (2.0 km away)"]
    assert gym.status == "pending"
    attempts = gym.client.get(f"/occurrences/{gym.occurrence_id}/verifications")
    assert [a["status"] for a in attempts.json()] == ["rejected"]


def test_a_code_works_once(gym: Gym) -> None:
    gym.calibrate()
    challenge = gym.ask().json()
    gym.send(challenge, FAR_AWAY)
    again = gym.send(challenge)
    assert again.status_code == 410
    assert gym.status == "pending"


def test_an_old_or_a_wrong_code(gym: Gym, session: Session) -> None:
    gym.calibrate()
    challenge = gym.ask().json()
    assert gym.send(challenge, code="0000").json()["error"]["code"] == "code_wrong"
    old = utc_now() - timedelta(seconds=1)
    session.execute(update(ChallengeRow).values(expires_at=old))
    session.expire_all()
    assert gym.send(challenge).json()["error"]["code"] == "code_expired"


def test_a_file_that_isnt_a_photo(gym: Gym) -> None:
    response = gym.calibrate(b"%PDF-1.7 not a photo")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "bad_photo"


def test_my_photo_is_mine(gym: Gym, bob: TestClient, tmp_path: Path) -> None:
    gym.calibrate()
    challenge = gym.ask().json()
    form = {"challenge_id": challenge["id"], "code": challenge["code"], **GYM}
    photo = {"photo": jpeg()}
    assert bob.post("/verifications", data=form, files=photo).status_code == 404

    sent = gym.send(challenge).json()
    link = f"/verifications/{sent['id']}/photo"
    mine = gym.client.get(link)  # follows the redirect
    assert mine.headers["Content-Type"] == "image/jpeg"
    disk_link = gym.client.get(link, follow_redirects=False).headers["Location"]
    for url in (
        link,
        disk_link,
        f"/verifications/{sent['id']}",
        f"/quests/{gym.quest_id}/calibration",
        f"/occurrences/{gym.occurrence_id}/verifications",
    ):
        assert bob.get(url).status_code == 404


def test_logged_out_is_a_401(client: TestClient) -> None:
    some = uuid4()
    assert client.get(f"/quests/{some}/calibration").status_code == 401
    assert client.get(f"/verifications/{some}").status_code == 401
    body = {"occurrence_id": str(some)}
    assert client.post("/verifications/challenges", json=body).status_code == 401
    form = {"challenge_id": str(some), "code": "ABCD", **GYM}
    photo = {"photo": jpeg()}
    assert client.post("/verifications", data=form, files=photo).status_code == 401
    url = f"/quests/{some}/calibration"
    assert client.post(url, data=GYM, files=photo).status_code == 401


def test_another_proof_needs_no_calibration(alice: TestClient) -> None:
    quest = {"title": "Meditate", "days_of_week": [1]}
    quest_id = alice.post("/quests", json=quest).json()["id"]
    url = f"/quests/{quest_id}/calibration"
    refused = alice.post(url, data=GYM, files={"photo": jpeg()})
    assert refused.json()["error"]["code"] == "wrong_method"


def test_checks_and_places_are_kept_apart(
    gym: Gym, storage: LocalDiskStorage, tmp_path: Path
) -> None:
    """The bucket deletes old checks. A place is needed as long as the quest lives."""
    gym.calibrate()
    gym.send(gym.ask().json())
    assert sorted(folder.name for folder in tmp_path.iterdir()) == ["checks", "places"]


def test_moving_your_place_takes_a_day(gym: Gym, session: Session) -> None:
    first = gym.calibrate().json()
    assert (first["calibrated_at"] is not None, first["next_from"]) == (True, None)
    second = gym.calibrate().json()
    assert second["calibrated_at"] == first["calibrated_at"]  # the old one still counts
    assert second["next_from"] is not None

    a_day = timedelta(hours=24, seconds=1)
    session.execute(
        update(CalibrationRow).values(active_from=CalibrationRow.active_from - a_day)
    )
    url = f"/quests/{gym.quest_id}/calibration"
    third = gym.client.get(url).json()
    assert third["calibrated_at"] > first["calibrated_at"]
    assert third["next_from"] is None


def test_a_phone_that_does_not_know_where_it_is(gym: Gym) -> None:
    gym.calibrate()
    unsure = {**GYM, "accuracy": "400"}
    refused = gym.send(gym.ask().json(), unsure)
    assert refused.status_code == 422
    assert "only knows its place to within 400 m" in refused.json()["error"]["message"]
    assert gym.send(gym.ask().json(), {**GYM, "accuracy": "35"}).status_code == 202
