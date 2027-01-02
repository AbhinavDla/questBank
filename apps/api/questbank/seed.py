"""Create demo data. Running it twice changes nothing.

python -m questbank.seed            a demo user with three weeks of history
python -m questbank.seed --load 500 as well: users for the load test
"""

import argparse
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import func, insert, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from questbank.db import SessionLocal
from questbank.identity.domain import User
from questbank.identity.models import UserRow
from questbank.identity.repository import SessionRepository, UserRepository
from questbank.identity.security import hash_password
from questbank.identity.service import IdentityService, utc_now
from questbank.ledger.domain import Account
from questbank.ledger.money import Money
from questbank.ledger.repository import LedgerRepository, Memo, transfer
from questbank.ledger.service import PledgeService, PledgeTerms
from questbank.quests.check_in import CheckInService
from questbank.quests.domain import local_day
from questbank.quests.models import QuestRow
from questbank.quests.repository import QuestRepository
from questbank.quests.service import QuestService
from questbank.settings import get_settings
from questbank.verification.domain import verifiers
from questbank.wiring import build_bus, settle

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo-password-123"
EVERY_DAY = frozenset(range(1, 8))
DAYS = 20


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--load", type=int, default=0, metavar="USERS")
    load = parser.parse_args().load
    if make_url(get_settings().database_url).host not in {"localhost", "db"}:
        raise SystemExit("Refusing to seed a database that isn't local")
    with SessionLocal() as db:
        if UserRepository(db).get_by_email(DEMO_EMAIL) is None:
            add_demo_user(db)
            print(f"Created {DEMO_EMAIL}, password {DEMO_PASSWORD}")
        if load:
            add_load_users(db, load)
            print(f"{load} load users are ready")


def add_demo_user(db: Session) -> None:
    """Three weeks, played day by day through the real services."""
    users = UserRepository(db)
    identity = IdentityService(db, users, SessionRepository(db))
    user, _ = identity.register(
        DEMO_EMAIL, DEMO_PASSWORD, "Demo", "America/Los_Angeles"
    )
    user = identity.end_practice_week(user)
    clock = utc_now() - timedelta(days=DAYS)

    def now() -> datetime:
        return clock

    quests = QuestService(db, QuestRepository(db), now)
    for title in ("Meditate", "Read 20 pages"):
        quests.create(user, title, EVERY_DAY)
    for day in range(DAYS):
        settle(SessionLocal, clock)
        db.expire_all()
        if day in (0, 14):  # the second pledge is still running today
            _pledge(db, user, now, days=14)
        for number, (row, _) in enumerate(quests.today(user)[1]):
            if (day + 3 * number) % 7 > 1:  # two days off in a row, each week
                check_in = CheckInService(db, verifiers, build_bus(db), now)
                check_in.honor(user, row.id, "Done before breakfast")
        clock += timedelta(days=1)
    settle(SessionLocal, clock)


def _pledge(db: Session, user: User, now: Callable[[], datetime], days: int) -> None:
    first = local_day(now(), user.timezone)
    wallet, amount = (Account.EXTERNAL, Account.WALLET), Money(6000)
    memo = Memo("Money set aside")
    transfer(LedgerRepository(db), user.id, f"demo:{first}", amount, *wallet, memo)
    terms = PledgeTerms(amount, first, first + timedelta(days=days - 1), honor_ok=True)
    PledgeService(db, now).lock(user, terms, f"demo:{first}")


def add_load_users(db: Session, count: int) -> None:
    """load0@example.com, load1@... One hash for all: Argon2 is slow on purpose."""
    like = UserRow.email.like("load%@example.com")
    have = db.scalar(select(func.count()).where(like)) or 0
    if have >= count:
        return
    password_hash = hash_password("load-test-password")
    users = [
        User(f"load{n}@example.com", password_hash, "Load", "UTC")
        for n in range(have, count)
    ]
    for user in users:
        UserRepository(db).add(user)
    db.execute(
        insert(QuestRow),
        [
            {
                "user_id": user.id,
                "title": title,
                "task_type": "general",
                "days_of_week": sorted(EVERY_DAY),
                "verification_method": "honor",
            }
            for user in users
            for title in ("Meditate", "Read", "Stretch")
        ],
    )
    db.commit()


if __name__ == "__main__":
    main()
