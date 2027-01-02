"""One leader enqueues the periodic jobs. Any other copy waits as a spare."""

import logging
import threading

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from questbank.jobs.queue import enqueue

log = logging.getLogger("questbank.scheduler")
LEADER_KEY = 20_270_117  # any number, as long as every copy uses the same one
PERIODIC = ("check_leetcode", "settle", "remind", "tidy")


def run_scheduler(
    engine: Engine, stop: threading.Event, every: float = 900, retry: float = 30
) -> None:
    """Needs a direct connection: a pooler would hand our lock to a stranger."""
    while not stop.is_set():
        try:
            with engine.connect() as conn:
                conn = conn.execution_options(isolation_level="AUTOCOMMIT")
                if conn.scalar(text(f"SELECT pg_try_advisory_lock({LEADER_KEY})")):
                    _lead(engine, conn, stop, every)
        except SQLAlchemyError:  # the lock went with the connection: start over
            log.exception("the scheduler lost its database")
        stop.wait(retry)


def _lead(
    engine: Engine, conn: Connection, stop: threading.Event, every: float
) -> None:
    log.info("this copy is the scheduler now")
    sessions = sessionmaker(engine)
    while not stop.is_set():
        conn.execute(text("SELECT 1"))  # fails if we lost the lock
        with sessions.begin() as db:
            for kind in PERIODIC:
                enqueue(db, kind, {})
        stop.wait(every)
    conn.execute(text(f"SELECT pg_advisory_unlock({LEADER_KEY})"))
