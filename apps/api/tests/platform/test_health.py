from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.identity.service import utc_now
from questbank.jobs.metrics import queue_numbers
from questbank.jobs.queue import JobRow
from questbank.main import app


@pytest.fixture
def no_database(client: TestClient) -> Iterator[TestClient]:
    nowhere = create_engine("postgresql+psycopg://x@localhost:1/x")
    app.dependency_overrides[get_session] = lambda: Session(nowhere)
    yield client


def test_live_and_ready(client: TestClient) -> None:
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").json()["database"] == "ok"


def test_without_a_database_we_are_alive_but_not_ready(
    no_database: TestClient,
) -> None:
    assert no_database.get("/health/live").status_code == 200
    assert no_database.get("/health/ready").status_code == 503


def test_the_queue_in_numbers(session: Session) -> None:
    now = utc_now()
    for status, minutes in [("ready", 20), ("ready", 1), ("ready", -5), ("dead", 60)]:
        run_at = now - timedelta(minutes=minutes)
        session.add(JobRow(kind="x", payload={}, status=status, run_at=run_at))
    session.flush()
    assert queue_numbers(session, now) == {
        "jobs_ready": 2,  # the third isn't due yet
        "jobs_dead": 1,
        "oldest_job_seconds": 1200,
    }
