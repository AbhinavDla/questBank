from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from questbank.helpers.gym.models import ExerciseRow, SetRow, WorkoutRow
from questbank.helpers.gym.schemas import SetIn
from questbank.helpers.gym.service import GymHelper
from questbank.identity.service import utc_now
from questbank.ledger.domain import Account
from questbank.quests.models import OccurrenceRow
from questbank.quests.stats import days_without_log, history
from questbank.quests.task_types import VerificationMethod
from tests.world import World


class Lifter:
    def __init__(self, client: TestClient, db: Session) -> None:
        self.client, self.db = client, db
        client.patch("/me", json={"units": "lb"})
        self.new_day("Arms")

    def new_day(self, title: str) -> None:
        """Another quest is the simplest way to another workout."""
        quest = {"title": title, "days_of_week": [*range(1, 8)], "task_type": "gym"}
        self.client.post("/quests", json=quest)
        self.id = self.client.get("/today").json()["occurrences"][-1]["id"]
        self.url = f"/occurrences/{self.id}"

    def helper(self) -> dict[str, Any]:
        return dict(self.client.get(f"{self.url}/helper").json())

    def exercise(self, name: str) -> dict[str, Any]:
        found = self.client.get("/exercises", params={"q": name}).json()
        return dict(next(e for e in found if e["name"] == name))

    def lift(self, name: str, weight: float, *reps: int) -> dict[str, Any]:
        for n in reps:
            body = {"exercise_id": self.exercise(name)["id"]}
            response = self.client.post(
                f"{self.url}/sets", json={**body, "weight": weight, "reps": n}
            )
            assert response.status_code == 201, response.text
        return dict(response.json())

    def days_pass(self, days: int) -> None:
        """Move the workouts of so far into the past."""
        back = timedelta(days=days)
        workouts = update(WorkoutRow).values(done_on=WorkoutRow.done_on - back)
        self.db.execute(workouts)
        self.db.execute(update(SetRow).values(created_at=SetRow.created_at - back))
        self.db.expire_all()


@pytest.fixture
def lifter(alice: TestClient, session: Session) -> Lifter:
    return Lifter(alice, session)


def test_the_first_time_the_rules_suggest(lifter: Lifter) -> None:
    view = lifter.helper()
    assert (view["kind"], view["source"], view["muscles"]) == ("gym", "fresh", ["arms"])
    assert [e["name"] for e in view["exercises"]][0] == "Barbell curl"
    assert len(view["exercises"]) == 4
    assert view["exercises"][0]["target"] is None


def test_only_what_your_gym_has(lifter: Lifter) -> None:
    lifter.client.patch("/me", json={"equipment": ["dumbbells"]})
    kinds = {e["equipment"] for e in lifter.helper()["exercises"]}
    assert kinds == {"dumbbells", "bodyweight"}


def test_next_time_it_repeats_and_says_how_much(lifter: Lifter) -> None:
    lifter.lift("Barbell curl", 70, 12, 12, 12)
    lifter.lift("Triceps pushdown", 50, 10, 9, 8)
    lifter.days_pass(7)
    lifter.new_day("Arms")
    view = lifter.helper()
    assert view["source"] == "repeat"
    hints = {e["name"]: (e["last"], e["target"]) for e in view["exercises"]}
    last, target = hints["Barbell curl"]
    assert [s["weight"] for s in last] == [70, 70, 70]
    assert target == {"weight": 75, "reps": 8}
    assert hints["Triceps pushdown"][1] == {"weight": 50, "reps": 9}

    fresh = lifter.client.put(
        f"{lifter.url}/workout", json={"muscles": ["arms"], "fresh": True}
    )
    assert len(fresh.json()["exercises"]) == 4
    assert fresh.json()["exercises"][0]["last"] == last  # still knows


def test_another_split_starts_fresh_with_its_own_numbers(lifter: Lifter) -> None:
    lifter.lift("Barbell curl", 70, 12)
    lifter.days_pass(7)
    lifter.new_day("Arms and chest")
    view = lifter.helper()
    assert view["source"] == "fresh"
    assert view["exercises"][1]["last"][0]["weight"] == 70  # chest comes first


def test_swap_and_add_your_own(lifter: Lifter) -> None:
    mine = {"name": "Spider curl", "muscle": "arms", "equipment": "dumbbells"}
    created = lifter.client.post("/exercises", json=mine)
    assert created.status_code == 201
    again = lifter.client.post("/exercises", json=mine)
    assert again.json()["error"]["code"] == "exercise_exists"
    ids = [lifter.exercise("Hammer curl")["id"], created.json()["id"]]
    body = {"muscles": ["arms"], "exercise_ids": ids}
    lifter.client.put(f"{lifter.url}/workout", json=body)
    assert [e["id"] for e in lifter.helper()["exercises"]] == ids


def test_a_new_plan_keeps_what_you_did(lifter: Lifter) -> None:
    lifter.lift("Barbell curl", 70, 12)
    view = lifter.client.put(f"{lifter.url}/workout", json={"muscles": ["legs"]})
    exercises = view.json()["exercises"]
    assert exercises[0]["muscle"] == "legs"
    assert (exercises[-1]["name"], len(exercises[-1]["sets"])) == ("Barbell curl", 1)


def test_records_and_progress(lifter: Lifter) -> None:
    first = lifter.lift("Dumbbell curl", 50, 10)
    assert first["new_record"] is False  # nothing to compare it with
    assert lifter.lift("Dumbbell curl", 55, 8)["new_record"] is True
    assert lifter.lift("Dumbbell curl", 50, 9)["new_record"] is False
    (record,) = lifter.client.get("/me/records").json()
    assert (record["weight"], record["reps"]) == (55, 8)
    url = f"/exercises/{record['exercise_id']}/history"
    (point,) = lifter.client.get(url).json()
    assert (len(point["sets"]), point["estimated_max"]) == (3, 69.7)
    (workout,) = lifter.client.get("/me/workouts").json()
    assert (workout["total_sets"], workout["exercises"]) == (3, ["Dumbbell curl"])


def test_a_set_can_change_until_the_night(lifter: Lifter) -> None:
    saved = lifter.lift("Dumbbell curl", 50, 10)
    url = f"/sets/{saved['id']}"
    changed = lifter.client.patch(url, json={"weight": 52.5, "reps": 10})
    assert changed.json()["weight"] == 52.5
    lifter.db.execute(
        update(OccurrenceRow)
        .where(OccurrenceRow.id == UUID(lifter.id))
        .values(local_date=utc_now().date() - timedelta(days=3))
    )
    lifter.db.expire_all()
    for refused in (
        lifter.client.patch(url, json={"weight": 1, "reps": 1}),
        lifter.client.delete(url),
        lifter.client.post(
            f"{lifter.url}/sets",
            json={"exercise_id": str(uuid4()), "weight": 1, "reps": 1},
        ),
    ):
        assert refused.json()["error"]["code"] == "occurrence_settled"


def test_bad_numbers(lifter: Lifter) -> None:
    body = {"exercise_id": lifter.exercise("Dumbbell curl")["id"]}
    for weight, reps in ((-1, 5), (10, 0), ("ten", 5)):
        wrong = {**body, "weight": weight, "reps": reps}
        assert lifter.client.post(f"{lifter.url}/sets", json=wrong).status_code == 422


def test_not_mine_and_logged_out(
    lifter: Lifter, bob: TestClient, client: TestClient
) -> None:
    saved = lifter.lift("Dumbbell curl", 50, 10)
    mine = {"name": "Spider curl", "muscle": "arms", "equipment": "dumbbells"}
    own = lifter.client.post("/exercises", json=mine).json()["id"]
    set_body = {"exercise_id": own, "weight": 1, "reps": 1}
    for response in (
        bob.get(f"{lifter.url}/helper"),
        bob.put(f"{lifter.url}/workout", json={"muscles": ["arms"]}),
        bob.post(f"{lifter.url}/sets", json=set_body),
        bob.patch(f"/sets/{saved['id']}", json={"weight": 1, "reps": 1}),
        bob.delete(f"/sets/{saved['id']}"),
        bob.get(f"/exercises/{own}/history"),
    ):
        assert response.status_code == 404
    assert bob.get("/exercises", params={"q": "Spider"}).json() == []
    assert bob.get("/me/records").json() == bob.get("/me/workouts").json() == []
    client.cookies.clear()
    for url in (f"{lifter.url}/helper", "/exercises", "/me/records", "/me/workouts"):
        assert client.get(url).status_code == 401


def test_other_tasks_get_the_general_helper(alice: TestClient) -> None:
    alice.post("/quests", json={"title": "Meditate", "days_of_week": [*range(1, 8)]})
    occurrence = alice.get("/today").json()["occurrences"][0]["id"]
    assert alice.get(f"/occurrences/{occurrence}/helper").json()["kind"] == "general"


def test_a_tired_muscle_is_forgiven_and_paid_back(session: Session) -> None:
    world = World(session)
    world.quest("Workout: chest")
    world.quest("Read")
    world.time = utc_now() - timedelta(days=1)  # the rule looks at the real clock
    world.pledge(1400)
    chest = world.occurrence(0)
    workout = WorkoutRow(
        user_id=world.user.id,
        occurrence_id=world.occurrence(1).id,
        done_on=world.time.date(),
        muscles=["chest"],
        exercise_ids=[],
    )
    session.add(workout)
    session.flush()
    bench = select(ExerciseRow).where(ExerciseRow.name == "Bench press")
    exercise = session.scalars(bench).one()
    session.add(
        SetRow(workout_id=workout.id, exercise_id=exercise.id, weight_kg=60, reps=8)
    )
    session.commit()
    world.time = utc_now() + timedelta(hours=6)
    world.settle()
    while chest.status == "pending":  # settlement closes a day at 3 a.m.
        world.time += timedelta(hours=6)
        world.settle()
    assert world.money(Account.EARNED_BACK)[0] == 100  # chest came back, reading didn't
    assert world.money(Account.AT_RISK)[0] == 100
    day = history(session, world.user.id, chest.local_date, chest.local_date)
    assert [d.status for d in day] == ["excused", "pending"]


def test_a_photo_without_a_set_is_shown_in_the_stats(session: Session) -> None:
    world = World(session)
    gym = world.quest("Gym")
    for day in range(2):
        world.go_to(day)
        occurrence = world.occurrence()
        world.check_in.complete(world.user, occurrence.id, VerificationMethod.PHOTO)
        session.commit()
    today = world.time.date()
    assert days_without_log(session, gym.id, today) == 1  # today can still get one
    assert days_without_log(session, gym.id, today + timedelta(days=1)) == 2
    bench = session.scalars(select(ExerciseRow.id).limit(1)).one()
    a_set = SetIn(exercise_id=bench, weight=60, reps=5)
    GymHelper(session, world.now).add_set(world.user, world.occurrence(), a_set)
    assert days_without_log(session, gym.id, today + timedelta(days=1)) == 1


def test_a_set_that_is_sent_twice_is_saved_once(
    lifter: Lifter, bob: TestClient
) -> None:
    curl = lifter.exercise("Barbell curl")["id"]
    entry = {"id": str(uuid4()), "exercise_id": curl, "weight": 70, "reps": 10}
    url = f"{lifter.url}/sets"
    first, again = (lifter.client.post(url, json=entry).json() for _ in range(2))
    assert first["id"] == again["id"] == entry["id"]
    (planned,) = [e for e in lifter.helper()["exercises"] if e["id"] == curl]
    assert len(planned["sets"]) == 1

    bob.post("/quests", json={"title": "Gym", "days_of_week": [*range(1, 8)]})
    his = bob.get("/today").json()["occurrences"][0]["id"]
    stolen = bob.post(f"/occurrences/{his}/sets", json=entry)
    assert stolen.status_code == 404  # somebody else's set, and he learns nothing


def test_a_workout_with_a_name(lifter: Lifter, bob: TestClient) -> None:
    curl, press = (lifter.exercise(n)["id"] for n in ("Barbell curl", "Bench press"))
    url = "/me/workout-templates"
    arms = {"name": " Arms A ", "muscles": ["arms"], "exercise_ids": [curl]}
    assert lifter.client.post(url, json=arms).status_code == 201
    both = {**arms, "name": "Arms A", "exercise_ids": [curl, press]}
    (saved,) = lifter.client.post(url, json=both).json()  # the same name: replaced
    assert lifter.helper()["templates"] == [saved]
    assert (saved["name"], saved["exercise_ids"]) == ("Arms A", [curl, press])

    unknown = {**arms, "exercise_ids": [str(uuid4())]}
    assert lifter.client.post(url, json=unknown).status_code == 404
    mine = f"{url}/{saved['id']}"
    assert bob.delete(mine).status_code == 404
    bob.post("/auth/logout")
    assert bob.post(url, json=arms).status_code == 401
    assert bob.delete(mine).status_code == 401
    assert lifter.client.delete(mine).status_code == 204
    assert lifter.helper()["templates"] == []
