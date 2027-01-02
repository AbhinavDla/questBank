from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from questbank.db import Base


class GoogleAccountRow(Base):
    """Which Google account belongs to which user. At most one each way."""

    __tablename__ = "google_accounts"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    subject: Mapped[str] = mapped_column(Text, unique=True)  # Google's own ID
    email: Mapped[str] = mapped_column(Text)  # only to show it
    calendar_token: Mapped[str | None] = mapped_column(Text)  # encrypted
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
