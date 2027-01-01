import json
import logging
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from questbank.identity.errors import BadCredentials
from questbank.identity.login_limiter import TooManyAttempts
from questbank.identity.repository import SessionRepository, UserRepository
from questbank.identity.service import IdentityService
from questbank.main import app
from questbank.observability import JsonFormatter


@app.get("/boom", include_in_schema=False)  # a route that only tests use
def boom() -> None:
    raise RuntimeError("secret detail")


def test_response_carries_a_request_id(client: TestClient) -> None:
    assert client.get("/health").headers["X-Request-ID"]


def test_an_incoming_request_id_is_reused(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "abcd-1234"})
    assert response.headers["X-Request-ID"] == "abcd-1234"


def test_a_hostile_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "x" * 5000})
    assert len(response.headers["X-Request-ID"]) == 36


def test_unknown_route_uses_our_error_shape(client: TestClient) -> None:
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_validation_error_names_the_field(client: TestClient) -> None:
    response = client.post("/auth/login", json={"email": "not-an-email"})
    error = response.json()["error"]
    assert response.status_code == 422
    assert set(error["fields"]) == {"email", "password"}


def test_unexpected_error_hides_the_details(client: TestClient) -> None:
    quiet = TestClient(app, raise_server_exceptions=False)
    response = quiet.get("/boom", headers={"X-Request-ID": "abcd-1234"})
    assert response.status_code == 500
    assert response.json()["error"]["request_id"] == "abcd-1234"
    assert "secret detail" not in response.text


def test_log_lines_are_json() -> None:
    record = logging.LogRecord("t", logging.INFO, "f", 1, "hi %s", ("you",), None)
    assert json.loads(JsonFormatter().format(record))["message"] == "hi you"


class Clock:
    def __init__(self) -> None:
        self.time = datetime(2027, 1, 4, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.time


def test_the_sixth_bad_login_is_blocked_until_the_window_passes(
    session: Session,
) -> None:
    clock = Clock()
    service = IdentityService(
        session, UserRepository(session), SessionRepository(session), clock
    )
    service.register("a@example.com", "correct horse battery", "A", "UTC")
    for _ in range(5):
        with pytest.raises(BadCredentials):
            service.login("a@example.com", "wrong")

    with pytest.raises(TooManyAttempts) as blocked:  # even the right password
        service.login("a@example.com", "correct horse battery")
    assert blocked.value.headers == {"Retry-After": "901"}

    clock.time += timedelta(minutes=15, seconds=1)
    user, _ = service.login("a@example.com", "correct horse battery")
    assert user.email == "a@example.com"


def test_only_our_web_app_may_read_answers(client: TestClient) -> None:
    ours = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert ours.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    other = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in other.headers
