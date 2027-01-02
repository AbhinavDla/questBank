from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session, sessionmaker

from questbank.identity.login_limiter import WINDOW, LoginFailureRow
from questbank.identity.models import AccountTokenRow, SessionRow
from questbank.jobs.queue import JobRow
from questbank.reminders.models import ReminderRow

KEEP_JOBS = timedelta(days=7)  # long enough to look into yesterday's problem


def tidy(sessions: sessionmaker[Session], now: datetime) -> None:
    """Delete what nobody needs any more. Dead jobs stay until a person looks."""
    with sessions.begin() as db:
        db.execute(delete(SessionRow).where(SessionRow.expires_at < now))
        db.execute(delete(AccountTokenRow).where(AccountTokenRow.expires_at < now))
        db.execute(
            delete(LoginFailureRow).where(LoginFailureRow.failed_at < now - WINDOW)
        )
        db.execute(
            delete(ReminderRow).where(ReminderRow.local_date < (now - KEEP_JOBS).date())
        )
        db.execute(
            delete(JobRow).where(
                JobRow.status == "done", JobRow.run_at < now - KEEP_JOBS
            )
        )
