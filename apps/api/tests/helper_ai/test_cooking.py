from typing import Any

import pytest
from fastapi.testclient import TestClient

from questbank.helpers.cooking.recipes import (
    QUICK_PICKS,
    Question,
    Recipe,
    breaks_diet,
    quick_picks,
    usable,
)
from tests.fake_claude import FakeClaude


def recipe(title: str = "Soup", minutes: int = 20, *ingredients: str) -> dict[str, Any]:
    return {
        "title": title,
        "minutes": minutes,
        "ingredients": list(ingredients) or ["1 onion"],
        "steps": ["Cook it."],
        "why_it_fits": "Fast",
    }


@pytest.mark.parametrize(
    ("ingredient", "diet", "breaks"),
    [
        ("200 g chicken", "vegetarian", True),
        ("2 eggs", "vegetarian", False),
        ("2 eggs", "vegan", True),
        ("1 eggplant", "vegan", False),
        ("1 can coconut milk", "vegan", False),
        ("1 cup milk", "vegan", True),
        ("2 tbsp peanut butter", "dairy_free", False),
        ("2 tbsp peanut butter", "nut_free", True),
        ("1 butternut squash", "nut_free", False),
        ("2 tbsp pesto", "nut_free", True),
        ("rice noodles", "gluten_free", False),
        ("200 g pasta", "gluten_free", True),
        ("vegan sausage", "vegetarian", False),
        ("4 slices bacon", "halal", True),
        ("12 shrimps", "kosher", True),
    ],
)
def test_the_diet_is_checked_in_code(ingredient: str, diet: str, breaks: bool) -> None:
    dish = Recipe(**recipe("Dish", 20, ingredient))
    assert breaks_diet(dish, [diet]) is breaks


def test_the_schema_cant_count_minutes() -> None:
    ideas = [Recipe(**recipe(minutes=minutes)) for minutes in (20, 45, 30)]
    assert [r.minutes for r in usable(ideas, Question(minutes=30))] == [20, 30]


def test_plan_b_works_for_every_diet() -> None:
    everything = ["vegan", "gluten_free", "halal", "kosher", "dairy_free", "nut_free"]
    assert len(quick_picks(everything)) == 3
    assert len(quick_picks([])) == 3
    assert all(r.minutes <= 30 for r in QUICK_PICKS)


@pytest.fixture
def kitchen(alice: TestClient) -> str:
    quest = {"title": "Cook dinner", "days_of_week": [*range(1, 8)]}
    alice.post("/quests", json=quest)
    occurrence = alice.get("/today").json()["occurrences"][0]["id"]
    return f"/occurrences/{occurrence}"


QUIZ = {"craving": "spicy", "minutes": 30, "fridge": "rice"}


def test_ideas_are_asked_for_once(
    alice: TestClient, kitchen: str, claude: FakeClaude
) -> None:
    alice.patch("/me", json={"diet_prefs": ["vegetarian"]})
    claude.will_say({"recipes": [recipe("Chili"), recipe("Steak", 20, "1 beef steak")]})
    view = alice.post(f"{kitchen}/recipes", json=QUIZ).json()
    assert [r["title"] for r in view["ideas"]] == ["Chili"]  # the steak is out
    assert "vegetarian" in str(claude.requests[0]["messages"])

    alice.post(f"{kitchen}/recipes", json=QUIZ)
    reopened = alice.get(f"{kitchen}/helper").json()
    assert reopened["ideas"] == view["ideas"]
    assert (reopened["quiz"], len(claude.requests)) == (QUIZ, 1)


def test_other_ideas_know_the_first_ones(
    alice: TestClient, kitchen: str, claude: FakeClaude
) -> None:
    for title in ("Chili", "Curry", "3", "4", "5", "6"):
        claude.will_say({"recipes": [recipe(title)]})
        body = {**QUIZ, "again": True}
        view = alice.post(f"{kitchen}/recipes", json=body).json()
        assert view["ideas"][0]["title"] == title
    assert "Chili" in str(claude.requests[1]["messages"])
    response = alice.post(f"{kitchen}/recipes", json=body)
    assert response.json()["error"]["code"] == "no_more_ideas"


def test_when_claude_is_down(
    alice: TestClient, kitchen: str, claude: FakeClaude
) -> None:
    claude.will_fail()
    view = alice.post(f"{kitchen}/recipes", json=QUIZ).json()
    assert (view["sorry"], view["ideas"], len(view["quick_picks"])) == (True, [], 3)
    claude.will_say({"recipes": [recipe("Chili")]})  # a failure isn't remembered
    assert alice.post(f"{kitchen}/recipes", json=QUIZ).json()["sorry"] is False


def test_with_ai_turned_off(alice: TestClient, kitchen: str) -> None:
    assert alice.post(f"{kitchen}/recipes", json=QUIZ).json()["sorry"] is True


def test_saved_recipes(alice: TestClient, bob: TestClient, kitchen: str) -> None:
    for _ in range(2):  # twice is fine
        (saved,) = alice.post("/me/recipes", json=recipe("Chili")).json()
    assert alice.get(f"{kitchen}/helper").json()["saved"] == [saved]
    url = f"/me/recipes/{saved['id']}"
    assert bob.delete(url).status_code == 404
    assert alice.delete(url).status_code == 204


def test_not_mine_and_logged_out(
    alice: TestClient, bob: TestClient, client: TestClient, kitchen: str
) -> None:
    assert bob.post(f"{kitchen}/recipes", json=QUIZ).status_code == 404
    client.cookies.clear()
    assert client.post(f"{kitchen}/recipes", json=QUIZ).status_code == 401
    assert client.post("/me/recipes", json=recipe()).status_code == 401
    assert client.delete("/me/recipes/" + "0" * 32).status_code == 401
