import base64
import binascii
import json
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Annotated, Protocol
from uuid import UUID

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy import Select, tuple_
from sqlalchemy.orm import InstrumentedAttribute

from questbank.errors import AppError

Position = tuple[datetime, UUID]


class BadCursor(AppError):
    status_code = 422
    code = "bad_cursor"
    message = "That page link is not valid"


class HasPosition(Protocol):
    @property
    def created_at(self) -> datetime: ...
    @property
    def id(self) -> UUID: ...


def encode_cursor(created_at: datetime, row_id: UUID) -> str:
    raw = json.dumps([created_at.isoformat(), str(row_id)])
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> Position:
    try:
        created_at, row_id = json.loads(base64.urlsafe_b64decode(cursor))
        return datetime.fromisoformat(created_at), UUID(row_id)
    except (ValueError, TypeError, AttributeError, binascii.Error) as exc:
        raise BadCursor() from exc


class PageQuery:
    """`?limit=20&cursor=...`, the same for every list."""

    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        cursor: str | None = None,
    ) -> None:
        self.limit = limit
        self.after = decode_cursor(cursor) if cursor else None

    def apply[T](
        self,
        stmt: Select[T],
        created_at: InstrumentedAttribute[datetime],
        row_id: InstrumentedAttribute[UUID],
    ) -> Select[T]:
        """Newest first. One row extra, to learn if there is a next page."""
        if self.after is not None:
            stmt = stmt.where(tuple_(created_at, row_id) < self.after)
        return stmt.order_by(created_at.desc(), row_id.desc()).limit(self.limit + 1)


Paging = Annotated[PageQuery, Depends()]


class Page[Item](BaseModel):
    items: list[Item]
    next_cursor: str | None  # None: this was the last page

    @classmethod
    def build[Row: HasPosition](
        cls, rows: Sequence[Row], query: PageQuery, show: Callable[[Row], Item]
    ) -> "Page[Item]":
        page = rows[: query.limit]
        more = len(rows) > query.limit
        return cls(
            items=[show(row) for row in page],
            next_cursor=encode_cursor(page[-1].created_at, page[-1].id)
            if more
            else None,
        )
