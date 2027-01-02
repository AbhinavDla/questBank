import pytest
from fastapi.testclient import TestClient


def test_me_returns_your_own_profile(alice: TestClient, bob: TestClient) -> None:
    assert alice.get("/me").json()["display_name"] == "Alice"
    assert bob.get("/me").json()["display_name"] == "Bob"


def test_you_can_edit_your_display_name_and_timezone(alice: TestClient) -> None:
    response = alice.patch(
        "/me", json={"display_name": "Al", "timezone": "Asia/Kolkata"}
    )

    assert response.status_code == 200
    assert response.json()["display_name"] == "Al"
    assert alice.get("/me").json()["timezone"] == "Asia/Kolkata"


def test_editing_your_profile_never_touches_someone_else(
    alice: TestClient, bob: TestClient
) -> None:
    alice.patch("/me", json={"display_name": "Al"})

    assert bob.get("/me").json()["display_name"] == "Bob"


def test_email_cannot_be_changed_here(alice: TestClient) -> None:
    response = alice.patch("/me", json={"email": "evil@example.com"})

    assert response.status_code == 422
    assert alice.get("/me").json()["email"] == "alice@example.com"


def test_bad_timezone_is_422(alice: TestClient) -> None:
    assert alice.patch("/me", json={"timezone": "Not/AZone"}).status_code == 422


def test_empty_display_name_is_422(alice: TestClient) -> None:
    assert alice.patch("/me", json={"display_name": ""}).status_code == 422


def test_patch_me_without_login_is_401(client: TestClient) -> None:
    assert client.patch("/me", json={"display_name": "X"}).status_code == 401


def test_preferences_are_saved(alice: TestClient) -> None:
    wanted = {
        "units": "lb",
        "week_start": 7,
        "equipment": ["barbell", "cables"],
        "diet_prefs": ["vegetarian"],
        "screen_time_stake_enabled": True,
    }
    assert alice.patch("/me", json=wanted).status_code == 200
    me = alice.get("/me").json()
    assert {name: me[name] for name in wanted} == wanted


@pytest.mark.parametrize(
    "bad", [{"units": "stone"}, {"week_start": 8}, {"equipment": ["sword"]}]
)
def test_unknown_preferences_are_422(alice: TestClient, bad: dict[str, object]) -> None:
    assert alice.patch("/me", json=bad).status_code == 422
