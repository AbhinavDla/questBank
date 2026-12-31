from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.identity.models import UserRow

GOOD = {
    "email": "maya@example.com",
    "password": "correct horse battery",
    "display_name": "Maya",
    "timezone": "America/Los_Angeles",
}


# --- register (#7, AUTH-1) -------------------------------------------------


def test_register_creates_the_account_and_logs_you_in(client: TestClient) -> None:
    response = client.post("/auth/signup", json=GOOD)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "maya@example.com"
    assert "password" not in body and "password_hash" not in body
    assert client.get("/me").status_code == 200  # the cookie works


def test_register_sets_a_safe_cookie(client: TestClient) -> None:
    response = client.post("/auth/signup", json=GOOD)

    cookie = response.headers["set-cookie"].lower()
    assert "session=" in cookie
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie


def test_register_stores_an_argon2id_hash(client: TestClient, session: Session) -> None:
    client.post("/auth/signup", json=GOOD)

    row = session.scalars(select(UserRow)).one()
    assert row.password_hash.startswith("$argon2id$")
    assert GOOD["password"] not in row.password_hash


def test_duplicate_email_is_409_and_makes_no_second_account(
    client: TestClient, session: Session
) -> None:
    client.post("/auth/signup", json=GOOD)

    response = client.post("/auth/signup", json={**GOOD, "email": "MAYA@example.com"})

    assert response.status_code == 409
    assert response.json()["error"] == {
        "code": "email_taken",
        "message": "Couldn't create an account with those details",
    }
    assert len(session.scalars(select(UserRow)).all()) == 1


def test_short_password_is_422(client: TestClient) -> None:
    response = client.post("/auth/signup", json={**GOOD, "password": "short"})
    assert response.status_code == 422


def test_malformed_email_is_422(client: TestClient) -> None:
    response = client.post("/auth/signup", json={**GOOD, "email": "david@"})
    assert response.status_code == 422


def test_unknown_timezone_is_422(client: TestClient) -> None:
    response = client.post("/auth/signup", json={**GOOD, "timezone": "Mars/Base"})
    assert response.status_code == 422


# --- /me needs a session ---------------------------------------------------


def test_me_without_a_cookie_is_401(client: TestClient) -> None:
    response = client.get("/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_me_with_a_made_up_cookie_is_401(client: TestClient) -> None:
    client.cookies.set("session", "made-up-token")
    assert client.get("/me").status_code == 401
