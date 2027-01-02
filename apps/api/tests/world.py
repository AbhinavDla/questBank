"""One user, one clock, and the real services on a real database."""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from questbank.identity.domain import User
from questbank.identity.repository import UserRepository
from questbank.ledger.domain import Account
from questbank.ledger.models import LedgerEntryRow, PledgeRow
from questbank.ledger.money import Money
from questbank.ledger.repository import LedgerRepository, transfer
from questbank.ledger.service import PledgeService, PledgeTerms
from questbank.quests.check_in import CheckInService, Timing
from questbank.quests.models import OccurrenceRow, QuestRow
from questbank.quests.repository import QuestRepository
from questbank.quests.service import QuestService
from questbank.verification.domain import verifiers
from questbank.wiring import build_bus, settle

MONDAY = date(2027, 1, 11)
DAILY = frozenset(range(1, 8))


class World:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.time = datetime.combine(MONDAY, time(12), UTC)
        self.user = User("w@example.com", "x", "W", "UTC")
        UserRepository(db).add(self.user)
        self.quests = QuestService(db, QuestRepository(db), self.now)
        self.pledges = PledgeService(db, self.now)
        self.check_in = CheckInService(db, verifiers, build_bus(db), self.now)
        self.ledger = LedgerRepository(db)

    def now(self) -> datetime:
        return self.time

    def go_to(self, day: int, hour: int = 12) -> None:
        """Day 0 is the Monday."""
        self.time = datetime.combine(MONDAY + timedelta(days=day), time(hour), UTC)

    def quest(self, title: str, days: frozenset[int] = DAILY) -> QuestRow:
        return self.quests.create(self.user, title, days)

    def pledge(self, cents: int, days: int = 7) -> PledgeRow:
        today = self.time.date()
        wallet = (Account.EXTERNAL, Account.WALLET)
        transfer(self.ledger, self.user.id, f"d{today}", Money(cents), *wallet)
        terms = PledgeTerms(
            Money(cents), today, today + timedelta(days=days - 1), honor_ok=True
        )
        return self.pledges.lock(self.user, terms, f"pledge-{today}")

    def today(self) -> list[tuple[str, str, bool]]:
        """Each card on Today: title, status, and if a makeup is on it."""
        self.db.expire_all()
        cards = self.quests.today(self.user)[1]
        return [(row.quest.title, row.status, bool(makeup)) for row, makeup in cards]

    def occurrence(self, number: int = 0) -> OccurrenceRow:
        return self.quests.today(self.user)[1][number][0]

    def honor(self, number: int = 0) -> None:
        sentence = "I really did this"
        self.check_in.honor(self.user, self.occurrence(number).id, sentence)

    def sit(self, minutes: int, number: int = 0) -> Timing:
        """At the desk with the app open, taking each photo it asks for."""
        occurrence = self.occurrence(number)
        timing = self.check_in.keep_timing(self.user, occurrence.id)
        for _ in range(minutes):
            self.time += timedelta(minutes=1)
            timing = self.check_in.keep_timing(self.user, occurrence.id)
            if timing.photo_due_at:
                timing = self.check_in.answer_photo(
                    self.user, occurrence.id, lambda: "checks/photo.jpg"
                )
        return timing

    def sessions(self) -> sessionmaker[Session]:
        """New sessions for a job, inside this test's own transaction."""
        return sessionmaker(
            self.db.connection(), join_transaction_mode="create_savepoint"
        )

    def settle(self) -> None:
        settle(self.sessions(), self.time)
        self.db.expire_all()

    def money(self, *accounts: Account) -> tuple[int, ...]:
        """Balances, after checking that the whole ledger still adds up to zero."""
        assert sum(self.db.scalars(select(LedgerEntryRow.amount_cents))) == 0
        balances = self.ledger.balances(self.user.id)
        return tuple(balances[account] for account in accounts)
