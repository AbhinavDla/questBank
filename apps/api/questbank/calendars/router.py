from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from functools import lru_cache
from typing import Annotated

import httpx2
from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from questbank.ai import Claude, get_quick_client
from questbank.cache import get_redis
from questbank.calendars.events import BadCalendar, CalendarEvent, read_events
from questbank.calendars.fetch import MAX_BYTES, fetch_calendar
from questbank.calendars.suggestions import by_claude, by_rules, group
from questbank.db import get_session
from questbank.identity.dependencies import CurrentUser
from questbank.identity.domain import User
from questbank.identity.service import utc_now
from questbank.quests.repository import QuestRepository
from questbank.rate_limit import RateLimiter
from questbank.settings import get_settings

router = APIRouter(tags=["calendar"])
TWO_WEEKS = timedelta(days=14)


class SuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    days_of_week: list[int]
    times: int
    is_habit: bool
    added: bool


@lru_cache
def import_limit() -> RateLimiter:
    return RateLimiter(get_redis(), "calendar", limit=10, window_seconds=3600)


@lru_cache
def get_http() -> httpx2.Client:
    return httpx2.Client()


ImportLimit = Annotated[RateLimiter, Depends(import_limit)]


@router.post("/calendar/suggestions")
def suggest(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_session)],
    limit: ImportLimit,
    http: Annotated[httpx2.Client, Depends(get_http)],
    link: Annotated[str | None, Form(max_length=1000)] = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> list[SuggestionOut]:
    """Reads the calendar once. The link is as good as a password, so we don't
    keep it, and we don't keep the events either."""
    limit.enforce(str(user.id))

    def read() -> list[CalendarEvent]:
        if link:
            ics = fetch_calendar(link, http)
        elif file:
            ics = file.file.read(MAX_BYTES + 1)
        else:
            raise BadCalendar("Paste a link or choose a file")
        if len(ics) > MAX_BYTES:
            raise BadCalendar("That calendar is too large")
        now = utc_now()
        return read_events(ics, user.timezone, now, now + TWO_WEEKS)

    return suggestions(db, user, read)


def suggestions(
    db: Session, user: User, read: Callable[[], list[CalendarEvent]]
) -> list[SuggestionOut]:
    """The same for a link, a file and Google: only the reading is different."""
    titles = {quest.title.casefold() for quest in QuestRepository(db).active(user.id)}
    db.commit()  # gives the connection back before the slow part
    found = group(read(), user.timezone)
    settings = get_settings()
    if settings.ai_enabled and found:
        claude = Claude(get_quick_client(), settings.small_model)
        found = by_claude(claude, user.id, found)
    else:
        found = by_rules(found)
    return [
        SuggestionOut.model_validate(replace(c, added=c.title.casefold() in titles))
        for c in sorted(found, key=lambda c: (not c.is_habit, -c.times, c.title))
    ]
