from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from questbank.db import Base


class UserRow(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_is_lowercase"),
        CheckConstraint(
            "char_length(display_name) BETWEEN 1 AND 40", name="display_name_length"
        ),
        CheckConstraint("units IN ('kg', 'lb')", name="units_allowed"),
        CheckConstraint("week_start BETWEEN 1 AND 7", name="week_start_range"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(String(40))
    avatar_url: Mapped[str | None] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(Text)
    units: Mapped[str] = mapped_column(Text, server_default="kg")
    week_start: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    money_stake_enabled: Mapped[bool] = mapped_column(server_default="true")
    hardcore_mode: Mapped[bool] = mapped_column(server_default="false")
    practice_week_ends_on: Mapped[date | None]
    equipment: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    diet_prefs: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    leetcode_username: Mapped[str] = mapped_column(Text, server_default="")
    theme_preset: Mapped[str] = mapped_column(Text, server_default="default")
    theme_mode: Mapped[str] = mapped_column(Text, server_default="system")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class SessionRow(Base):
    __tablename__ = "sessions"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
