from uuid import uuid4

from fastapi.testclient import TestClient

URL = "/me/shopping-list"


def test_from_a_recipe_to_the_shop(alice: TestClient) -> None:
    alice.post(URL, json={"items": ["1 cup rice", "Salt"]})
    rows = alice.post(URL, json={"items": ["Salt", "3 eggs"]}).json()
    assert [row["item"] for row in rows] == ["1 cup rice", "3 eggs", "Salt"]
    rice = f"{URL}/{rows[0]['id']}"
    assert alice.patch(rice, json={"bought": True}).json()["bought"] is True
    assert alice.get(URL).json()[-1]["item"] == "1 cup rice"  # missing things first
    assert alice.delete(f"{URL}/bought").status_code == 204
    assert [row["item"] for row in alice.get(URL).json()] == ["3 eggs", "Salt"]


def test_bought_last_week_and_needed_again(alice: TestClient) -> None:
    (salt,) = alice.post(URL, json={"items": ["Salt"]}).json()
    alice.patch(f"{URL}/{salt['id']}", json={"bought": True})
    (again,) = alice.post(URL, json={"items": ["Salt"]}).json()
    assert again["bought"] is False


def test_nobody_fills_the_database(alice: TestClient) -> None:
    for batch in range(7):
        items = [f"thing {batch}-{n}" for n in range(30)]
        last = alice.post(URL, json={"items": items})
    assert last.json()["error"]["code"] == "list_full"


def test_whose_list(client: TestClient, alice: TestClient, bob: TestClient) -> None:
    (salt,) = alice.post(URL, json={"items": ["Salt"]}).json()
    assert bob.get(URL).json() == []
    for item in (salt["id"], uuid4()):
        ticked = bob.patch(f"{URL}/{item}", json={"bought": True})
        assert ticked.status_code == 404
    bob.post("/auth/logout")
    assert bob.get(URL).status_code == 401
    assert bob.delete(f"{URL}/bought").status_code == 401
