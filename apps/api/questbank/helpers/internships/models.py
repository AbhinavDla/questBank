from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from questbank.db import Base


class ApplicationRow(Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(
            "status IN ('applied', 'interview', 'offer', 'rejected')", name="status"
        ),
        # Only rows that aren't deleted: you may add a link again after a mistake
        Index(
            "uq_applications_link",
            "user_id",
            "url",
            "applied_on",
            unique=True,
            postgresql_where="deleted_at IS NULL",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    occurrence_id: Mapped[UUID] = mapped_column(
        ForeignKey("quest_occurrences.id", ondelete="CASCADE"), index=True
    )
    company: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    applied_on: Mapped[date]
    status: Mapped[str] = mapped_column(Text, default="applied")
    # What makes an application a solid one
    resume_tailored: Mapped[bool] = mapped_column(server_default="false")
    referral_asked: Mapped[bool] = mapped_column(server_default="false")
    follow_up_on: Mapped[date | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
    # Soft delete: it stops counting, and we can still see that it was there
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
