import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from questbank.db import Base, get_session
from questbank.identity import models  # noqa: F401  (registers the tables on Base)
from questbank.main import app
from tests.helpers import register

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://questbank:questbank@localhost:5432/questbank_test",
)


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(engine)  # clean up after a crashed earlier run
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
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
