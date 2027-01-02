"""A calendar file in, events out. Nobody else needs to know what ICS is."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import recurring_ical_events
from icalendar import Calendar

from questbank.errors import AppError


class BadCalendar(AppError):
    status_code = 422
    code = "bad_calendar"
    message = "We couldn't read that calendar"


@dataclass(frozen=True)
class CalendarEvent:
    title: str
    starts_at: datetime


def read_events(
    ics: bytes, timezone: str, start: datetime, end: datetime
) -> list[CalendarEvent]:
    """Each repeat of a repeating event is an event of its own."""
    try:
        found = recurring_ical_events.of(Calendar.from_ical(ics)).between(start, end)
        events = [
            CalendarEvent(
                str(item.get("SUMMARY", "")).strip()[:80],
                instant(item["DTSTART"].dt, timezone),
            )
            for item in found
        ]
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise BadCalendar() from error
    return sorted((e for e in events if e.title), key=lambda e: e.starts_at)


def instant(value: date | datetime, timezone: str) -> datetime:
    if not isinstance(value, datetime):  # an all-day event is just a date
        value = datetime.combine(value, time.min)
    if value.tzinfo is None:  # "floating" time means the user's own zone
        value = value.replace(tzinfo=ZoneInfo(timezone))
    return value.astimezone(UTC)
