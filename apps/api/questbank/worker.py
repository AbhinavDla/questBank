"""The second program in our image: no HTTP, only jobs.

python -m questbank.worker
"""

import logging
import signal
import threading
import time
from types import FrameType

from sqlalchemy import create_engine

from questbank.db import SessionLocal
from questbank.identity.service import utc_now
from questbank.jobs.metrics import report
from questbank.jobs.queue import run_one
from questbank.jobs.scheduler import run_scheduler
from questbank.observability import configure_logging
from questbank.settings import get_settings
from questbank.wiring import job_handlers

log = logging.getLogger("questbank.worker")


def main() -> None:
    configure_logging()
    stop = threading.Event()

    def ask_to_stop(signum: int, frame: FrameType | None) -> None:
        stop.set()  # finish the current job, then leave the loop

    signal.signal(signal.SIGTERM, ask_to_stop)
    signal.signal(signal.SIGINT, ask_to_stop)

    settings = get_settings()
    direct = create_engine(settings.direct_database_url or settings.database_url)
    scheduler = threading.Thread(target=run_scheduler, args=(direct, stop), daemon=True)
    scheduler.start()
    handlers = job_handlers(SessionLocal)
    log.info("worker started")
    next_report = 0.0
    while not stop.is_set():
        if time.monotonic() >= next_report:
            next_report = time.monotonic() + 60
            with SessionLocal() as db:
                report(db, utc_now())
        if not run_one(SessionLocal, handlers):
            stop.wait(1)  # the queue is empty; SIGTERM wakes us at once
    scheduler.join(timeout=5)
    log.info("worker stopped")


if __name__ == "__main__":
    main()
