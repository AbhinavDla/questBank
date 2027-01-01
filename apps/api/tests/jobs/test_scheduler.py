import threading
import time
from collections import Counter
from collections.abc import Iterator
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from questbank.identity.login_limiter import LoginFailureRow
from questbank.identity.models import SessionRow
from questbank.identity.service import utc_now
from questbank.jobs.queue import JobRow
from questbank.jobs.scheduler import PERIODIC, run_scheduler
from questbank.jobs.tidy import tidy
from questbank.wiring import job_handlers
from tests.world import World


@pytest.fixture
def clean_jobs(engine: Engine) -> Iterator[None]:
    yield
    with Session(engine) as db:
        db.execute(delete(JobRow))
        db.commit()


def test_every_periodic_job_has_a_handler(engine: Engine) -> None:
    assert set(PERIODIC) <= job_handlers(sessionmaker(engine)).keys()


@pytest.mark.usefixtures("clean_jobs")
def test_two_schedulers_enqueue_once(engine: Engine) -> None:
    stop = threading.Event()
    copies = [
        threading.Thread(target=run_scheduler, args=(engine, stop, 60, 0.05))
        for _ in range(2)
    ]
    for c in copies:
        c.start()
    time.sleep(0.5)
    stop.set()
    for c in copies:
        c.join(timeout=5)
    with Session(engine) as db:
        assert Counter(db.scalars(select(JobRow.kind))) == dict.fromkeys(PERIODIC, 1)


def test_tidy_deletes_only_what_is_over(session: Session) -> None:
    world, now = World(session), utc_now()
    week, hour = timedelta(days=8), timedelta(hours=1)
    for expires_at in (now - hour, now + hour):
        session.add(
            SessionRow(
                id=uuid4(),
                user_id=world.user.id,
                token_hash=str(uuid4()),
                expires_at=expires_at,
            )
        )
    for failed_at in (now - hour, now):
        session.add(LoginFailureRow(email="a@example.com", failed_at=failed_at))
    for status, run_at in [
        ("done", now - week),
        ("done", now),
        ("dead", now - week),
        ("ready", now),
    ]:
        session.add(JobRow(kind="x", payload={}, status=status, run_at=run_at))
    session.flush()
    tidy(world.sessions(), now)

    def count(table: type[SessionRow | LoginFailureRow | JobRow]) -> int:
        return session.scalar(select(func.count()).select_from(table)) or 0

    assert [count(t) for t in (SessionRow, LoginFailureRow, JobRow)] == [1, 1, 3]
