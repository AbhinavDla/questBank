"""AI answers, kept per task: opening it again is free, and nothing is lost."""

import hashlib
from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel
from sqlalchemy import DateTime, ForeignKey, Index, Text, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column

from questbank.db import Base
from questbank.errors import Conflict

MOST_ANSWERS = 6  # the first one, and five times "another idea"


class NoMoreIdeas(Conflict):
    code = "no_more_ideas"
    message = "That's enough ideas for one day. Pick one and start"


class SuggestionRow(Base):
    __tablename__ = "helper_suggestions"
    __table_args__ = (Index("ix_suggestions_task", "occurrence_id", "kind"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    occurrence_id: Mapped[UUID] = mapped_column(
        ForeignKey("quest_occurrences.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(Text)
    input_hash: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )


def fingerprint(question: BaseModel) -> str:
    """Short, and different as soon as one letter of the question is."""
    return hashlib.sha256(question.model_dump_json().encode()).hexdigest()


class Suggestions:
    """One kind of answer for one task."""

    def __init__(self, db: Session, occurrence_id: UUID, kind: str) -> None:
        self._db = db
        self._occurrence_id = occurrence_id
        self._kind = kind

    def all(self) -> Sequence[SuggestionRow]:
        """Newest first. Old answers stay, so "another idea" can avoid them."""
        return self._db.scalars(
            select(SuggestionRow)
            .where(
                SuggestionRow.occurrence_id == self._occurrence_id,
                SuggestionRow.kind == self._kind,
            )
            .order_by(SuggestionRow.created_at.desc())
        ).all()

    def room_for_one_more(self) -> Sequence[SuggestionRow]:
        rows = self.all()
        if len(rows) >= MOST_ANSWERS:
            raise NoMoreIdeas()
        return rows

    def save(self, question: BaseModel, payload: dict[str, Any]) -> SuggestionRow:
        row = SuggestionRow(
            occurrence_id=self._occurrence_id,
            kind=self._kind,
            input_hash=fingerprint(question),
            payload=payload,
        )
        self._db.add(row)
        self._db.commit()
        return row
