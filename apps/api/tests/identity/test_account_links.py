"""Forgotten password, a new password, a new email."""

from collections.abc import Callable
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from questbank import wiring
from questbank.identity.models import AccountTokenRow, UserRow
from questbank.identity.service import utc_now
from questbank.jobs.queue import JobRow, run_one
from questbank.mail import Email, LogMailer, SesMailer
from questbank.main import app
from tests.helpers import register

OLD = "correct horse battery"
NEW = "a much better password"


class Inbox:
    def __init__(self) -> None:
        self.emails: list[Email] = []

    def send(self, email: Email) -> None:
        self.emails.append(email)

    def token(self) -> str:
        return self.emails[-1].body.split("#")[1].split()[0]


@pytest.fixture
def inbox(monkeypatch: pytest.MonkeyPatch) -> Inbox:
    inbox = Inbox()
    monkeypatch.setattr(wiring, "get_mailer", lambda: inbox)
    return inbox


@pytest.fixture
def work(session: Session) -> Callable[[], None]:
    """Run every job that is waiting, like the worker does."""

    def run() -> None:
        session.flush()
        sessions = sessionmaker(
            session.connection(), join_transaction_mode="create_savepoint"
        )
        while run_one(sessions, wiring.job_handlers(sessions)):
            pass
        session.expire_all()

    return run


def login(email: str, password: str) -> int:
    client = TestClient(app, base_url="https://testserver")
    body = {"email": email, "password": password}
    return client.post("/auth/login", json=body).status_code


def forgot(client: TestClient, email: str = "alice@example.com") -> None:
    response = client.post("/auth/password-reset", json={"email": email})
    assert (response.status_code, response.json()) == (202, None)


def confirm(client: TestClient, token: str, password: str = NEW) -> int:
    body = {"token": token, "password": password}
    return client.post("/auth/password-reset/confirm", json=body).status_code


def test_reset_sets_the_password_and_logs_out_everywhere(
    alice: TestClient, inbox: Inbox, work: Callable[[], None], session: Session
) -> None:
    forgot(alice)
    work()
    assert inbox.emails[0].to == "alice@example.com"
    assert confirm(alice, inbox.token()) == 204
    assert alice.get("/me").status_code == 401
    assert login("alice@example.com", OLD) == 401
    assert login("alice@example.com", NEW) == 200
    verified = session.scalars(select(UserRow.email_verified_at)).one()
    assert verified is not None


def test_a_link_works_once_and_only_the_newest(
    alice: TestClient, inbox: Inbox, work: Callable[[], None]
) -> None:
    forgot(alice)
    work()
    first = inbox.token()
    forgot(alice)
    work()
    assert confirm(alice, first) == 410
    assert confirm(alice, inbox.token()) == 204
    assert confirm(alice, inbox.token()) == 410


def test_a_link_lasts_30_minutes(
    alice: TestClient, inbox: Inbox, work: Callable[[], None], session: Session
) -> None:
    forgot(alice)
    work()
    session.execute(
        update(AccountTokenRow).values(expires_at=utc_now() - timedelta(seconds=1))
    )
    assert confirm(alice, inbox.token()) == 410


def test_an_unknown_email_gets_the_same_answer_and_no_email(
    client: TestClient, inbox: Inbox, work: Callable[[], None]
) -> None:
    forgot(client, "nobody@example.com")
    work()
    assert inbox.emails == []


def test_the_link_itself_is_never_stored(
    alice: TestClient, inbox: Inbox, work: Callable[[], None], session: Session
) -> None:
    forgot(alice)
    work()
    stored = str(session.scalars(select(JobRow.payload)).all())
    stored += str(session.scalars(select(AccountTokenRow.token_hash)).all())
    assert inbox.token() not in stored


def test_a_short_new_password_is_422(client: TestClient) -> None:
    assert confirm(client, "x", "short") == 422


def test_changing_the_password_keeps_this_device_only(alice: TestClient) -> None:
    other = TestClient(app, base_url="https://testserver")
    other.post("/auth/login", json={"email": "alice@example.com", "password": OLD})
    wrong = {"current_password": "not this one", "new_password": NEW}
    assert alice.post("/me/password", json=wrong).status_code == 403
    right = {"current_password": OLD, "new_password": NEW}
    assert alice.post("/me/password", json=right).status_code == 204
    assert alice.get("/me").status_code == 200
    assert other.get("/me").status_code == 401


def test_a_new_email_counts_once_its_link_is_opened(
    alice: TestClient, inbox: Inbox, work: Callable[[], None]
) -> None:
    body = {"password": OLD, "new_email": "New@example.com"}
    assert alice.post("/me/email", json=body).status_code == 202
    work()
    assert inbox.emails[0].to == "new@example.com"
    assert alice.get("/me").json()["email"] == "alice@example.com"

    token = {"token": inbox.token()}
    logged_out = TestClient(app, base_url="https://testserver")
    assert logged_out.post("/auth/email/confirm", json=token).status_code == 204
    assert alice.get("/me").json()["email"] == "new@example.com"
    work()
    assert inbox.emails[1].to == "alice@example.com"  # the old inbox hears about it


def test_a_new_email_needs_the_password(alice: TestClient) -> None:
    body = {"password": "not this one", "new_email": "new@example.com"}
    assert alice.post("/me/email", json=body).status_code == 403


def test_a_taken_email_is_never_revealed(
    alice: TestClient, bob: TestClient, inbox: Inbox, work: Callable[[], None]
) -> None:
    body = {"password": OLD, "new_email": "bob@example.com"}
    assert alice.post("/me/email", json=body).status_code == 202
    work()
    assert inbox.emails == []


def test_an_email_taken_in_the_meantime_is_409(
    alice: TestClient, client: TestClient, inbox: Inbox, work: Callable[[], None]
) -> None:
    body = {"password": OLD, "new_email": "new@example.com"}
    alice.post("/me/email", json=body)
    work()
    register(TestClient(app, base_url="https://testserver"), "new@example.com", "N")
    token = {"token": inbox.token()}
    assert alice.post("/auth/email/confirm", json=token).status_code == 409


def test_both_ways_to_send(caplog: pytest.LogCaptureFixture) -> None:
    email = Email("a@example.com", "Hello", "Body")
    with caplog.at_level("INFO", "questbank.mail"):
        LogMailer().send(email)
    assert "Body" in caplog.text

    class Ses:
        sent: dict[str, object] = {}

        def send_email(self, **sent: object) -> None:
            self.sent.update(sent)

    ses = Ses()
    SesMailer(ses, "hi@questbank.example").send(email)
    assert ses.sent["Destination"] == {"ToAddresses": ["a@example.com"]}
