import base64
import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.calendars.events import CalendarEvent
from questbank.google.client import (
    CALENDAR_SCOPE,
    GoogleSaidNo,
    GoogleUnavailable,
    HttpGoogle,
    Tokens,
    get_google,
    read_id_token,
)
from questbank.google.models import GoogleAccountRow
from questbank.google.service import revoke_google
from questbank.google.token_box import lock, unlock
from questbank.identity.models import UserRow
from questbank.identity.service import utc_now
from questbank.jobs.queue import JobRow
from questbank.main import app
from questbank.settings import get_settings

ME = "us-the-app"


def id_token(**changes: object) -> str:
    claims = {
        "iss": "https://accounts.google.com",
        "aud": ME,
        "exp": utc_now().timestamp() + 3600,
        "sub": "google-1",
        "email": "alice@gmail.com",
        "email_verified": True,
        "name": "Alice G",
        **changes,
    }
    body = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode()
    return f"header.{body.rstrip('=')}.signature"


class FakeGoogle:
    def __init__(self) -> None:
        self.claims: dict[str, object] = {}
        self.scopes = frozenset({CALENDAR_SCOPE})
        self.revoked: list[str] = []
        self.nonce = ""

    def exchange(self, code: str, verifier: str) -> Tokens:
        token = id_token(**{"nonce": self.nonce, **self.claims})
        return Tokens("access", "refresh-1", token, self.scopes)

    def refresh(self, refresh_token: str) -> str:
        assert refresh_token == "refresh-1"
        return "access-2"

    def revoke(self, refresh_token: str) -> None:
        self.revoked.append(refresh_token)

    def events(
        self, access_token: str, timezone: str, start: datetime, end: datetime
    ) -> list[CalendarEvent]:
        return [CalendarEvent("Gym", start), CalendarEvent("Standup", start)]


@pytest.fixture
def google(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeGoogle]:
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", ME)
    monkeypatch.setattr(settings, "google_redirect_uri", "https://api/callback")
    monkeypatch.setattr(
        settings, "token_key", SecretStr(Fernet.generate_key().decode())
    )
    fake = FakeGoogle()
    app.dependency_overrides[get_google] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_google, None)


def trip(
    client: TestClient, google: FakeGoogle, start: str = "/auth/google/start"
) -> str:
    """There and back. Returns the page that the person ends up on."""
    left = client.get(start, follow_redirects=False)
    assert left.status_code == 307
    asked = parse_qs(urlsplit(left.headers["location"]).query)
    assert asked["code_challenge_method"] == ["S256"]
    google.nonce = asked["nonce"][0]
    url = f"/auth/google/callback?code=abc&state={asked['state'][0]}"
    back = client.get(url, follow_redirects=False)
    assert back.status_code == 303
    return back.headers["location"].removeprefix(get_settings().web_url)


def connect(client: TestClient, google: FakeGoogle) -> str:
    return trip(client, google, "/me/google-calendar/start")


# --- Logging in ---


def test_a_new_person_gets_an_account_then_logs_in_again(
    client: TestClient, google: FakeGoogle, session: Session
) -> None:
    start = "/auth/google/start?timezone=Asia/Kolkata&units=lb"
    assert trip(client, google, start) == "/welcome"
    me = client.get("/me").json()
    assert (me["email"], me["timezone"], me["units"]) == (
        "alice@gmail.com",
        "Asia/Kolkata",
        "lb",
    )
    assert me["has_password"] is False
    google.claims = {"email": "renamed@gmail.com"}  # the same person, by "sub"
    assert trip(client, google) == "/today"
    assert len(session.scalars(select(UserRow)).all()) == 1


def sign_up(client: TestClient, email: str) -> None:
    body = {
        "email": email,
        "password": "correct horse battery",
        "display_name": "A",
        "timezone": "UTC",
    }
    assert client.post("/auth/signup", json=body).status_code == 201


def test_an_account_made_by_a_stranger_goes_to_the_owner_of_the_inbox(
    google: FakeGoogle, client: TestClient
) -> None:
    """Somebody signs up with your address, and waits for you to fill the account."""
    stranger = TestClient(app, base_url="https://testserver")
    sign_up(stranger, "alice@gmail.com")
    assert trip(client, google) == "/today"
    assert client.get("/me").status_code == 200
    assert stranger.get("/me").status_code == 401
    login = {"email": "alice@gmail.com", "password": "correct horse battery"}
    assert stranger.post("/auth/login", json=login).status_code == 401


def test_an_address_google_doesnt_run_is_no_proof_for_an_old_account(
    client: TestClient, google: FakeGoogle
) -> None:
    sign_up(TestClient(app, base_url="https://testserver"), "alice@work.example")
    google.claims = {"email": "alice@work.example"}
    assert trip(client, google) == "/login?problem=google_use_password"
    google.claims["hd"] = "work.example"  # a company whose mail is at Google
    assert trip(client, google) == "/today"


def test_a_trip_that_this_browser_didnt_start_is_refused(
    client: TestClient, google: FakeGoogle
) -> None:
    """An attacker sends you their own link, to log you in to their account."""
    for url in (
        "/auth/google/callback?code=abc&state=theirs",
        "/auth/google/callback?error=access_denied",
    ):
        back = client.get(url, follow_redirects=False)
        assert back.headers["location"].endswith("/login?problem=google_reconnect")
    client.get("/auth/google/start", follow_redirects=False)
    back = client.get(
        "/auth/google/callback?code=abc&state=wrong", follow_redirects=False
    )
    assert "problem" in back.headers["location"]
    assert client.get("/me").status_code == 401


@pytest.mark.parametrize(
    "bad",
    [
        {"iss": "https://evil.example"},
        {"aud": "another-app"},
        {"exp": 1},
        {"nonce": "old"},
    ],
)
def test_a_statement_for_somebody_else_is_refused(bad: dict[str, object]) -> None:
    good = {"nonce": "n"}
    assert read_id_token(id_token(**good), ME, "n", utc_now()).subject == "google-1"
    with pytest.raises(GoogleSaidNo):
        read_id_token(id_token(**{**good, **bad}), ME, "n", utc_now())


def test_without_settings_there_is_no_button(client: TestClient) -> None:
    assert client.get("/auth/options").json() == {"google": False}
    assert client.get("/auth/google/start").status_code == 404


# --- The calendar ---


def test_connect_read_and_disconnect(
    alice: TestClient, google: FakeGoogle, session: Session
) -> None:
    assert connect(alice, google) == "/quests/import"
    stored = session.scalars(select(GoogleAccountRow.calendar_token)).one()
    assert stored and "refresh-1" not in stored
    assert alice.get("/me/connections").json()["calendar_connected"] is True

    found = alice.post("/me/google-calendar/suggestions").json()
    assert [(s["title"], s["is_habit"]) for s in found] == [
        ("Gym", True),
        ("Standup", False),
    ]
    assert "refresh-1" not in alice.get("/me/export").text
    assert stored not in alice.get("/me/export").text

    assert alice.delete("/me/google-calendar").status_code == 204
    assert alice.get("/me/connections").json()["calendar_connected"] is False
    assert alice.post("/me/google-calendar/suggestions").status_code == 409
    job = session.scalars(select(JobRow).where(JobRow.kind == "revoke_google")).one()
    revoke_google(google, job.payload["locked"])
    assert google.revoked == ["refresh-1"]


def test_deleting_the_account_hands_the_permission_back(
    alice: TestClient, google: FakeGoogle, session: Session
) -> None:
    connect(alice, google)
    alice.post("/me/delete", json={"password": "correct horse battery"})
    assert session.scalars(select(JobRow).where(JobRow.kind == "revoke_google")).one()
    assert session.scalars(select(GoogleAccountRow)).all() == []


def test_an_unticked_calendar_box_is_noticed(
    alice: TestClient, google: FakeGoogle
) -> None:
    google.scopes = frozenset({"openid"})
    assert connect(alice, google) == "/quests/import?problem=calendar_refused"


def test_one_google_account_cant_serve_two_users(
    alice: TestClient, bob: TestClient, google: FakeGoogle
) -> None:
    connect(alice, google)
    assert connect(bob, google) == "/quests/import?problem=google_taken"


def test_a_new_key_opens_what_the_old_one_locked(
    google: FakeGoogle, monkeypatch: pytest.MonkeyPatch
) -> None:
    locked, settings = lock("secret"), get_settings()
    assert settings.token_key
    old, new = settings.token_key.get_secret_value(), Fernet.generate_key().decode()
    monkeypatch.setattr(settings, "token_key", SecretStr(f"{new},{old}"))
    assert unlock(locked) == "secret"
    monkeypatch.setattr(settings, "token_key", SecretStr(new))
    with pytest.raises(GoogleSaidNo):
        unlock(locked)


# --- What we send, and what we make of the answers ---


def answering(status: int, body: object) -> HttpGoogle:
    reply = httpx2.MockTransport(lambda _: httpx2.Response(status, json=body))
    return HttpGoogle(httpx2.Client(transport=reply), ME, "secret", "https://cb")


def test_reads_recorded_events() -> None:
    items = [
        {"summary": "Gym", "start": {"dateTime": "2027-01-25T09:00:00-08:00"}},
        {"summary": "Trip", "start": {"date": "2027-01-25"}},
        {"start": {"date": "2027-01-25"}},  # no title
        {"summary": "Mum", "eventType": "birthday", "start": {"date": "2027-01-25"}},
    ]
    start = datetime(2027, 1, 25, tzinfo=UTC)
    events = answering(200, {"items": items}).events(
        "a", "America/Los_Angeles", start, start + timedelta(days=1)
    )
    assert events == [
        CalendarEvent("Gym", start.replace(hour=17)),
        CalendarEvent("Trip", start.replace(hour=8)),
    ]


def test_tokens_and_refusals() -> None:
    tokens = answering(200, {"access_token": "a", "scope": "x y"}).exchange("c", "v")
    assert tokens == Tokens("a", None, None, frozenset({"x", "y"}))
    with pytest.raises(GoogleSaidNo):
        answering(400, {"error": "invalid_grant"}).refresh("r")
    with pytest.raises(GoogleUnavailable):
        answering(500, {}).refresh("r")
    with pytest.raises(GoogleUnavailable):
        answering(500, {}).revoke("r")
    answering(400, {}).revoke("r")  # already gone is fine
    now = utc_now()
    for status, error in ((401, GoogleSaidNo), (500, GoogleUnavailable)):
        with pytest.raises(error):
            answering(status, {}).events("a", "UTC", now, now)
