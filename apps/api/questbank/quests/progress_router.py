from datetime import date, timedelta

from fastapi import APIRouter

from questbank.identity.dependencies import CurrentUser
from questbank.identity.service import utc_now
from questbank.ledger.domain import Account
from questbank.ledger.repository import LedgerRepository
from questbank.quests.domain import local_day
from questbank.quests.router import Db, Service
from questbank.quests.schemas import CalendarOut, MyStatsOut, StatsOut
from questbank.quests.stats import (
    Stats,
    completion,
    day_by_day,
    history,
    week_start,
)

router = APIRouter(tags=["progress"])


@router.get("/me/stats")
def my_stats(user: CurrentUser, db: Db) -> MyStatsOut:
    today = local_day(utc_now(), user.timezone)
    days = history(db, user.id, date.min, today)
    month = [d for d in days if d.day > today - timedelta(days=30)]
    week = [d for d in days if d.day >= week_start(today, user.week_start)]
    streaks = Stats.of([status for _, status in day_by_day(days)])
    ledger = LedgerRepository(db)
    return MyStatsOut(
        today_percent=completion(d.status for d in days if d.day == today),
        week_percent=completion(d.status for d in week),
        month=StatsOut(
            percent=completion(d.status for d in month),
            current_streak=streaks.current_streak,
            best_streak=streaks.best_streak,
        ),
        earned_back=ledger.paid_into(user.id, Account.EARNED_BACK),
        forfeited=ledger.paid_into(user.id, Account.FORFEITED),
    )


@router.get("/calendar")
def calendar(
    user: CurrentUser, service: Service, db: Db, week_of: date | None = None
) -> list[CalendarOut]:
    """Seven days, starting on the user's first day of the week."""
    today, _ = service.today(user)  # makes sure the coming days are planned
    first = week_start(week_of or today, user.week_start)
    days = history(db, user.id, first, first + timedelta(days=6))
    return [CalendarOut.model_validate(d) for d in days]
