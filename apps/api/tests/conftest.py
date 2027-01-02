import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

# Test what production does, whatever a developer's own .env says.
os.environ["SESSION_COOKIE_SECURE"] = "true"

from questbank.db import get_session
from questbank.main import app
from questbank.verification.leetcode import Solved, get_leetcode
from tests.helpers import register


class NoLeetCode:
    """No test talks to the real one. Every name exists, and solved nothing."""

    def exists(self, username: str) -> bool:
        return True

    def recent_solved(self, username: str) -> list[Solved]:
        return []


API_ROOT = Path(__file__).parents[1]
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://questbank:questbank@localhost:5432/questbank_test",
)


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """An empty database, built by the real migrations: triggers and all."""
    engine = create_engine(TEST_DATABASE_URL)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    config = Config(API_ROOT / "alembic.ini")
    config.attributes["database_url"] = TEST_DATABASE_URL
    command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    transaction.rollback()  # undo everything this test wrote
    connection.close()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """A logged-out client. https:// because the session cookie is Secure."""
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_leetcode] = NoLeetCode
    yield TestClient(app, base_url="https://testserver")
    app.dependency_overrides.clear()


@pytest.fixture
def alice(client: TestClient) -> TestClient:
    """Logged in as Alice."""
    return register(client, "alice@example.com", "Alice")


@pytest.fixture
def bob(alice: TestClient) -> TestClient:
    """Logged in as Bob: a second client with its own cookie jar, same database.

    Use alice and bob together for every "not yours" test.
    """
    return register(
        TestClient(app, base_url="https://testserver"), "bob@example.com", "Bob"
    )
