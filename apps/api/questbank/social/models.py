import secrets
from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from questbank.db import Base


def new_code() -> str:
    """12 random letters and digits. Nobody guesses 1 in 2^72."""
    return secrets.token_urlsafe(9)


class GroupRow(Base):
    __tablename__ = "groups"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text)
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    invite_code: Mapped[str] = mapped_column(Text, unique=True, default=new_code)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class MembershipRow(Base):
    """One person in one group, and what they show there. All off at first."""

    __tablename__ = "memberships"

    group_id: Mapped[UUID] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    share_completion: Mapped[bool] = mapped_column(server_default="false")
    share_titles: Mapped[bool] = mapped_column(server_default="false")
    share_lifts: Mapped[bool] = mapped_column(server_default="false")
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )


class FeedRow(Base):
    """ "Ana did 3 of 4 on Monday". One row per person and day, never one per tap."""

    __tablename__ = "feed_entries"
    __table_args__ = (
        # Leave the group, and your lines leave with you
        ForeignKeyConstraint(
            ["group_id", "user_id"],
            ["memberships.group_id", "memberships.user_id"],
            ondelete="CASCADE",
        ),
    )

    group_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    local_date: Mapped[date] = mapped_column(primary_key=True)
    done: Mapped[int]
    due: Mapped[int]
