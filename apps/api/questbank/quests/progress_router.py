from datetime import date, timedelta

from fastapi import APIRouter

from questbank.cache import CacheDep, cached
from questbank.identity.dependencies import CurrentUser
from questbank.identity.service import utc_now
from questbank.ledger.domain import Account
from questbank.ledger.repository import LedgerRepository
from questbank.quests.domain import local_day
from questbank.quests.router import Db, Service
from questbank.quests.schemas import CalendarOut, MyStatsOut
from questbank.quests.stats import history, my_numbers, stats_key, week_start

router = APIRouter(tags=["progress"])


@router.get("/me/stats")
def my_stats(user: CurrentUser, db: Db, cache: CacheDep) -> MyStatsOut:
    today = local_day(utc_now(), user.timezone)
    numbers = cached(
        cache, stats_key(user, today), 300, lambda: my_numbers(db, user, today)
    )
    ledger = LedgerRepository(db)
    return MyStatsOut(
        **numbers,
        # Money is never cached: an old balance is a wrong balance.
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
