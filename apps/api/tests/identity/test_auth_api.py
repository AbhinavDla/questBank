from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from questbank.identity.models import SessionRow, UserRow
from tests.helpers import register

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
    assert row.password_hash and row.password_hash.startswith("$argon2id$")
    assert GOOD["password"] not in row.password_hash


def test_duplicate_email_is_409_and_makes_no_second_account(
    client: TestClient, session: Session
) -> None:
    client.post("/auth/signup", json=GOOD)

    response = client.post("/auth/signup", json={**GOOD, "email": "MAYA@example.com"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"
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


# --- login (#9, AUTH-2) ----------------------------------------------------


def test_login_with_the_right_password_sets_the_cookie(client: TestClient) -> None:
    register(client, "maya@example.com", "Maya")
    client.cookies.clear()

    response = client.post(
        "/auth/login", json={"email": "maya@example.com", "password": GOOD["password"]}
    )

    assert response.status_code == 200
    assert "httponly" in response.headers["set-cookie"].lower()
    assert client.get("/me").status_code == 200


def test_wrong_password_and_unknown_email_get_the_same_401(
    client: TestClient,
) -> None:
    register(client, "maya@example.com", "Maya")
    client.cookies.clear()

    wrong_password = client.post(
        "/auth/login", json={"email": "maya@example.com", "password": "nope-nope-nope"}
    )
    unknown_email = client.post(
        "/auth/login", json={"email": "who@example.com", "password": "nope-nope-nope"}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    for body in (first := wrong_password.json(), second := unknown_email.json()):
        del body["error"]["request_id"]
    assert first == second
    assert wrong_password.json()["error"]["message"] == "Email or password is incorrect"


# --- logout (#12, AUTH-3) --------------------------------------------------


def test_logout_deletes_the_session_and_clears_the_cookie(
    alice: TestClient, session: Session
) -> None:
    old_token = alice.cookies.get("session")

    response = alice.post("/auth/logout")

    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()  # cookie cleared
    assert session.scalars(select(SessionRow)).all() == []
    # Even if someone kept a copy of the old cookie, it no longer works:
    alice.cookies.set("session", old_token or "")
    assert alice.get("/me").status_code == 401


def test_logout_without_a_session_is_401(client: TestClient) -> None:
    assert client.post("/auth/logout").status_code == 401


# --- sliding sessions (#13, AUTH-4) ----------------------------------------


def _set_expiry(session: Session, when: datetime) -> None:
    session.execute(update(SessionRow).values(expires_at=when))
    session.flush()


def test_a_session_from_10_days_ago_still_works_and_is_renewed(
    alice: TestClient, session: Session
) -> None:
    now = datetime.now(UTC)
    _set_expiry(session, now + timedelta(days=20))  # as if logged in 10 days ago

    assert alice.get("/me").status_code == 200

    session.expire_all()
    expires_at = session.scalars(select(SessionRow.expires_at)).one()
    assert expires_at > now + timedelta(days=29)


def test_an_expired_session_is_401(alice: TestClient, session: Session) -> None:
    _set_expiry(session, datetime.now(UTC) - timedelta(seconds=1))

    assert alice.get("/me").status_code == 401
