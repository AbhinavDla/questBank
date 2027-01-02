import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session, sessionmaker

from questbank.jobs.queue import JobRow, enqueue, run_one

NOW = datetime(2027, 1, 17, 12, tzinfo=UTC)


@pytest.fixture
def sessions(engine: Engine) -> Iterator[sessionmaker[Session]]:
    yield sessionmaker(engine, expire_on_commit=False)
    with Session(engine) as db:
        db.execute(delete(JobRow))
        db.commit()


def add_jobs(sessions: sessionmaker[Session], count: int) -> None:
    with sessions() as db:
        for n in range(count):
            db.add(JobRow(kind="note", payload={"n": n}, run_at=NOW))
        db.commit()


def test_a_rolled_back_change_leaves_no_job(sessions: sessionmaker[Session]) -> None:
    with sessions() as db:
        enqueue(db, "note", {"n": 1})
        db.rollback()
        assert db.scalars(select(JobRow)).all() == []


def test_two_workers_run_each_job_once(sessions: sessionmaker[Session]) -> None:
    add_jobs(sessions, 20)
    seen: list[int] = []

    def handler(db: Session, payload: dict[str, Any]) -> None:
        seen.append(payload["n"])

    def work() -> None:
        while run_one(sessions, {"note": handler}, lambda: NOW):
            pass

    workers = [threading.Thread(target=work) for _ in range(2)]
    for w in workers:
        w.start()
    for w in workers:
        w.join(timeout=10)
    assert sorted(seen) == list(range(20))


def test_a_failing_job_is_retried_then_dead(sessions: sessionmaker[Session]) -> None:
    add_jobs(sessions, 1)

    def broken(db: Session, payload: dict[str, Any]) -> None:
        raise RuntimeError("nope")

    # one minute apart, so each retry is past its backoff
    ticks = iter([NOW + timedelta(minutes=n) for n in range(20)])
    for _ in range(5):
        assert run_one(sessions, {"note": broken}, lambda: next(ticks))
    assert not run_one(sessions, {"note": broken}, lambda: next(ticks))
    with sessions() as db:
        job = db.scalars(select(JobRow)).one()
        assert (job.status, job.attempts) == ("dead", 5)
        assert job.last_error == "RuntimeError('nope')"


def test_a_job_whose_worker_died_is_picked_up_again(
    sessions: sessionmaker[Session],
) -> None:
    with sessions() as db:
        lost = JobRow(kind="note", payload={}, run_at=NOW, status="running")
        lost.locked_until = NOW - timedelta(seconds=1)
        db.add(lost)
        db.commit()
    assert run_one(sessions, {"note": lambda db, payload: None}, lambda: NOW)


def test_a_job_that_kills_the_worker_doesnt_come_back_forever(
    sessions: sessionmaker[Session],
) -> None:
    """It never fails, so nobody counts a failure: only the lease runs out."""
    past = NOW - timedelta(hours=1)
    with sessions() as db:
        db.add(
            JobRow(
                kind="note",
                payload={},
                status="running",
                attempts=5,
                run_at=past,
                locked_until=past,
            )
        )
        db.commit()
    assert run_one(sessions, {}, lambda: NOW) is False
    with sessions() as db:
        assert db.scalars(select(JobRow.status)).one() == "dead"
