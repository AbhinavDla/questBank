from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from questbank.quests.stats import (
    Stats,
    best_streak,
    completion,
    day_by_day,
    history,
    streak,
    week_start,
    whole_day,
)
from tests.world import World


@pytest.mark.parametrize(
    ("newest_first", "expected"),
    [
        ([], 0),
        (["completed", "completed", "missed", "completed"], 2),
        (["pending", "completed"], 1),  # today isn't over
        (["completed", "frozen", "completed"], 2),
        (["recovered", "completed"], 2),
        (["missed", "completed"], 0),
    ],
)
def test_streak(newest_first: list[str], expected: int) -> None:
    assert streak(newest_first) == expected


def test_the_best_streak_can_be_in_the_past() -> None:
    assert best_streak(["completed", "recovered", "missed", "completed"]) == 2


def test_two_of_three_is_66_percent_and_open_days_dont_count() -> None:
    assert completion(["completed", "completed", "missed", "pending"]) == 66
    assert completion(["pending"]) is None


def test_week_starts_on_the_users_day() -> None:
    thursday = date(2027, 1, 14)
    assert week_start(thursday, 1) == date(2027, 1, 11)
    assert week_start(thursday, 7) == date(2027, 1, 10)


@pytest.mark.parametrize(
    ("tasks", "expected"),
    [
        (["completed", "missed"], "missed"),
        (["completed", "pending"], "pending"),
        (["completed", "frozen"], "completed"),
        (["frozen"], "excused"),
    ],
)
def test_one_missed_task_breaks_the_day(tasks: list[str], expected: str) -> None:
    assert whole_day(tasks) == expected


def test_a_makeup_repairs_the_streak(session: Session) -> None:
    world = World(session)
    world.quest("Meditate")
    for day, does_it in enumerate([True, False, False, True]):
        world.go_to(day, hour=4)
        world.settle()
        if does_it:
            world.honor()
    days = history(session, world.user.id, date(2027, 1, 11), date(2027, 1, 14))
    # Tuesday's makeup was Wednesday, and Thursday made up for Wednesday.
    statuses = [status for _, status in day_by_day(days)]
    assert statuses == ["completed", "missed", "recovered", "completed"]
    assert Stats.of(statuses) == Stats(percent=75, current_streak=2, best_streak=2)


def test_my_numbers_over_http(alice: TestClient, bob: TestClient) -> None:
    every_day = {"title": "Meditate", "days_of_week": [*range(1, 8)]}
    quest = alice.post("/quests", json=every_day).json()
    assert alice.get("/me/stats").json()["month"]["percent"] is None
    task = alice.get("/today").json()["occurrences"][0]
    alice.post(f"/occurrences/{task['id']}/honor", json={"sentence": "Ten minutes"})

    mine = alice.get("/me/stats").json()
    assert (mine["today_percent"], mine["week_percent"]) == (100, 100)
    assert mine["month"]["current_streak"] == 1
    detail = alice.get(f"/quests/{quest['id']}").json()
    assert detail["stats"] == {"percent": 100, "current_streak": 1, "best_streak": 1}

    assert bob.get("/me/stats").json()["month"]["current_streak"] == 0
    assert bob.get("/calendar").json() == []
    bob.post("/auth/logout")
    assert bob.get("/me/stats").status_code == 401
    assert bob.get("/calendar").status_code == 401


def test_the_calendar_has_seven_days_from_the_first_weekday(alice: TestClient) -> None:
    every_day = {"title": "Meditate", "days_of_week": [*range(1, 8)]}
    alice.post("/quests", json=every_day)
    alice.patch("/me", json={"week_start": 7})
    days = [date.fromisoformat(d["day"]) for d in alice.get("/calendar").json()]
    assert days[-1].isoweekday() == 6  # a week from Sunday ends on Saturday
    assert len(days) <= 7
