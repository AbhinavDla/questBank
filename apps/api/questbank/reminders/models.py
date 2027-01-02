from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from questbank.db import Base


class PushDeviceRow(Base):
    """One browser on one device that said yes to notifications."""

    __tablename__ = "push_devices"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    endpoint: Mapped[str] = mapped_column(Text, unique=True)  # where to send it
    p256dh: Mapped[str] = mapped_column(Text)  # the device's public key
    auth: Mapped[str] = mapped_column(Text)  # a secret shared with the device
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ReminderRow(Base):
    """This reminder is done for this day. The key makes a second one impossible."""

    __tablename__ = "reminders"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    local_date: Mapped[date] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(Text, primary_key=True)  # morning or evening
