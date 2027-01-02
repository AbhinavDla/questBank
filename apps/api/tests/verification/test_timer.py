from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.quests.check_in import (
    CheckRejected,
    NoPhotoAsked,
    NotToday,
    PhotoFirst,
    PhotoMissed,
)
from questbank.verification.models import VerificationRow
from questbank.verification.timer import photo_moments
from tests.verification.conftest import jpeg
from tests.world import World


@pytest.fixture
def world(session: Session) -> World:
    world = World(session)
    world.quest("Guitar 30 min")
    return world


def still_here(world: World, seconds: int) -> int:
    world.time += timedelta(seconds=seconds)
    occurrence = world.occurrence().id
    return world.check_in.keep_timing(world.user, occurrence).counted_seconds


def finish(world: World) -> str:
    return world.check_in.finish_timer(world.user, world.occurrence().id).status


def test_the_photos_come_at_moments_nobody_knows() -> None:
    for _ in range(50):
        first, second, third, fourth = photo_moments([30, 30])
        assert 180 <= first <= 810 < 990 <= second <= 1620
        assert 1980 <= third <= 2610 < 2790 <= fourth <= 3420
    assert photo_moments([5]) == []  # too short to bother anybody


def test_the_whole_way(world: World, session: Session) -> None:
    with pytest.raises(CheckRejected, match="Start the timer first"):
        finish(world)
    world.sit(12)
    with pytest.raises(CheckRejected, match="18 min to go"):
        finish(world)
    world.sit(18)
    assert finish(world) == "completed"
    photos = select(VerificationRow).where(VerificationRow.photo_key.is_not(None))
    assert len(session.scalars(photos).all()) == 2
    assert finish(world) == "completed"  # a second tap changes nothing


def test_time_away_does_not_count(world: World) -> None:
    still_here(world, 0)
    assert still_here(world, 120) == 120  # a short look at a message is fine
    assert still_here(world, 121) == 120  # longer, and it stood still
    assert still_here(world, 15) == 135


def test_a_missed_photo_ends_the_run(world: World) -> None:
    occurrence = world.occurrence().id
    with pytest.raises(NoPhotoAsked):
        world.check_in.answer_photo(world.user, occurrence, lambda: "x")
    while not world.check_in.keep_timing(world.user, occurrence).photo_due_at:
        world.time += timedelta(minutes=1)
    with pytest.raises(PhotoFirst):
        finish(world)
    world.time += timedelta(seconds=71)
    with pytest.raises(PhotoMissed):
        still_here(world, 0)
    assert still_here(world, 0) == 0  # from the beginning


def test_midnight_ends_it(world: World) -> None:
    world.go_to(0, 23)
    occurrence = world.occurrence().id
    world.check_in.keep_timing(world.user, occurrence)
    world.time += timedelta(hours=2)
    with pytest.raises(NotToday):
        world.check_in.keep_timing(world.user, occurrence)


def test_through_the_api(alice: TestClient, bob: TestClient) -> None:
    every_day = [*range(1, 8)]
    alice.post("/quests", json={"title": "Guitar 30 min", "days_of_week": every_day})
    (card,) = alice.get("/today").json()["occurrences"]
    url = f"/occurrences/{card['id']}/timer"
    assert alice.post(url).json() == {
        "counted_seconds": 0,
        "minutes": 30,
        "minutes_with_makeup": 30,
        "photo_in_seconds": None,
    }
    files = {"photo": jpeg()}
    not_asked = alice.post(f"{url}/photo", files=files)
    assert not_asked.json()["error"]["code"] == "no_photo_asked"
    for path in (f"{url}/photo", f"/occurrences/{uuid4()}/timer/photo"):
        assert bob.post(path, files=files).status_code == 404
    bob.post("/auth/logout")
    assert bob.post(f"{url}/photo", files=files).status_code == 401
