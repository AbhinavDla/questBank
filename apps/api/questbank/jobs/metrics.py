import logging
import time
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from questbank.jobs.queue import JobRow

log = logging.getLogger("questbank.metrics")


def queue_numbers(db: Session, now: datetime) -> dict[str, int]:
    """Waiting jobs, dead jobs, and how many seconds the oldest has waited."""
    waiting, oldest = db.execute(
        select(func.count(), func.min(JobRow.run_at)).where(
            JobRow.status == "ready", JobRow.run_at <= now
        )
    ).one()
    dead = db.scalar(select(func.count()).where(JobRow.status == "dead"))
    return {
        "jobs_ready": waiting,
        "jobs_dead": dead or 0,
        "oldest_job_seconds": int((now - oldest).total_seconds()) if oldest else 0,
    }


def report(db: Session, now: datetime) -> None:
    """One log line that CloudWatch also reads as metrics (its "embedded metric
    format"), so there is no extra service to run."""
    numbers = queue_numbers(db, now)
    about = {
        "Timestamp": int(time.time() * 1000),
        "CloudWatchMetrics": [
            {
                "Namespace": "QuestBank",
                "Dimensions": [[]],
                "Metrics": [{"Name": name} for name in numbers],
            }
        ],
    }
    log.info("queue", extra={"fields": {"_aws": about, **numbers}})
