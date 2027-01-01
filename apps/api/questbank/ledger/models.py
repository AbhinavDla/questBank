from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from questbank.db import Base
from questbank.quests.models import OccurrenceRow


class PledgeRow(Base):
    __tablename__ = "pledges"
    __table_args__ = (
        CheckConstraint(
            "money_cents > 0 OR (money_cents = 0 AND screen_time_enabled)",
            name="something_at_stake",
        ),
        CheckConstraint("ends_on - starts_on BETWEEN 6 AND 59", name="days_7_to_60"),
        CheckConstraint(
            "status IN ('active', 'closing', 'completed', 'unlocked_early')",
            name="status_allowed",
        ),
        # The race-proof version of "one active pledge per user"
        Index(
            "uq_pledges_one_active",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        UniqueConstraint("user_id", "idempotency_key"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    money_cents: Mapped[int]
    rollover_cents: Mapped[int] = mapped_column(server_default="0")
    screen_time_enabled: Mapped[bool] = mapped_column(server_default="false")
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    status: Mapped[str] = mapped_column(Text, server_default="active")
    idempotency_key: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PledgeQuestRow(Base):
    """Which quests a pledge covers."""

    __tablename__ = "pledge_quests"
    __table_args__ = (CheckConstraint("weight BETWEEN 1 AND 5", name="weight_1_to_5"),)

    pledge_id: Mapped[UUID] = mapped_column(ForeignKey("pledges.id"), primary_key=True)
    quest_id: Mapped[UUID] = mapped_column(ForeignKey("quests.id"), primary_key=True)
    weight: Mapped[int] = mapped_column(SmallInteger, server_default="1")


class LedgerTransactionRow(Base):
    __tablename__ = "ledger_transactions"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key"),
        Index("ix_ledger_transactions_history", "user_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    idempotency_key: Mapped[str] = mapped_column(Text)
    # Which pledge's money this is. Empty for a deposit.
    pledge_id: Mapped[UUID | None] = mapped_column(ForeignKey("pledges.id"), index=True)
    occurrence_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("quest_occurrences.id")
    )
    description: Mapped[str] = mapped_column(Text, server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
    occurrence: Mapped["OccurrenceRow | None"] = relationship()
    entries: Mapped[list["LedgerEntryRow"]] = relationship(
        order_by="LedgerEntryRow.amount_cents"
    )


class LedgerEntryRow(Base):
    """Append-only: a trigger in the migration refuses UPDATE and DELETE."""

    __tablename__ = "ledger_entries"
    __table_args__ = (CheckConstraint("amount_cents <> 0", name="amount_not_zero"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    transaction_id: Mapped[UUID] = mapped_column(
        ForeignKey("ledger_transactions.id"), index=True
    )
    account: Mapped[str] = mapped_column(Text)
    amount_cents: Mapped[int]
