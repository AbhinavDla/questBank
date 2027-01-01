"""Found by the Day 24 load test: 200 people at once froze the whole API."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from anyio import CapacityLimiter
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from questbank import db
from questbank.main import app
from tests.helpers import register


@pytest.fixture
def two_connections(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Two connections for everybody, and little patience."""
    small = create_engine(engine.url, pool_size=2, max_overflow=0, pool_timeout=2)
    monkeypatch.setattr(db, "SessionLocal", lambda: Session(small))
    monkeypatch.setattr(db, "turns", CapacityLimiter(2))
    yield
    small.dispose()


@pytest.mark.usefixtures("two_connections")
def test_a_crowd_gets_through_two_connections(engine: Engine) -> None:
    with (
        TestClient(app, base_url="https://testserver") as client,
        ThreadPoolExecutor(100) as people,
    ):
        register(client, "crowd@example.com", "Crowd")
        try:
            answers = people.map(lambda _: client.get("/quests"), range(300))
            assert {answer.status_code for answer in answers} == {200}
        finally:  # this test commits for real, so it tidies up
            with engine.begin() as connection:
                connection.execute(text("DELETE FROM sessions"))
                connection.execute(text("DELETE FROM users"))


@pytest.mark.usefixtures("two_connections")
def test_when_it_stays_full_people_hear_about_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def never(self: object) -> None:
        raise TimeoutError

    monkeypatch.setattr(type(db.turns), "acquire", never)
    response = TestClient(app).get("/health")
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "5"
