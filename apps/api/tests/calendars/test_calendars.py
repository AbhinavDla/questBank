from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient

from questbank.ai import ClaudeUnavailable
from questbank.calendars.events import BadCalendar, CalendarEvent, read_events
from questbank.calendars.fetch import BadLink, fetch_calendar
from questbank.calendars.suggestions import Judged, JudgedList, by_claude, group
from questbank.identity.service import utc_now

MONDAY = datetime(2027, 1, 25, tzinfo=UTC)
LA = "America/Los_Angeles"


def ics(*events: str) -> bytes:
    blocks = [
        f"BEGIN:VEVENT\nUID:{n}\n{event}\nEND:VEVENT" for n, event in enumerate(events)
    ]
    return "\n".join(["BEGIN:VCALENDAR", *blocks, "END:VCALENDAR"]).encode()


@pytest.mark.parametrize(
    ("start", "hour"),
    [
        ("DTSTART;TZID=America/New_York:20270125T090000", 14),
        ("DTSTART:20270125T090000", 17),  # floating: the user's own zone
        ("DTSTART;VALUE=DATE:20270125", 8),  # all day: midnight in Los Angeles
        ("DTSTART:20270125T090000Z", 9),
    ],
)
def test_four_ways_to_write_a_time(start: str, hour: int) -> None:
    file = ics(f"SUMMARY:Gym\n{start}")
    (event,) = read_events(file, LA, MONDAY, MONDAY + timedelta(days=1))
    assert event.starts_at == MONDAY.replace(hour=hour)


def test_a_weekly_class_is_one_habit() -> None:
    file = ics(
        "SUMMARY:Piano\nDTSTART:20270104T170000\nRRULE:FREQ=WEEKLY;BYDAY=MO,WE",
        "SUMMARY:Dentist\nDTSTART:20270126T170000",
    )
    events = read_events(file, LA, MONDAY, MONDAY + timedelta(days=14))
    piano, dentist = group(events, LA)
    assert (piano.days_of_week, piano.times) == ((1, 3), 4)
    assert dentist.times == 1


@pytest.mark.parametrize("file", [b"not a calendar", b"\xff\xfe\x00", b""])
def test_a_file_that_isnt_a_calendar(file: bytes) -> None:
    with pytest.raises(BadCalendar):
        read_events(file, LA, MONDAY, MONDAY + timedelta(days=14))


# --- Links that a user typed ---


def web(
    seen: list[httpx2.Request], status: int = 200, body: bytes = b"ok"
) -> httpx2.Client:
    def answer(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(status, content=body)

    return httpx2.Client(transport=httpx2.MockTransport(answer))


def test_it_connects_to_the_address_it_checked() -> None:
    seen: list[httpx2.Request] = []
    body = fetch_calendar(
        "webcal://cal.example/a.ics", web(seen), lambda _: ["8.8.8.8"]
    )
    assert body == b"ok"
    assert str(seen[0].url) == "https://8.8.8.8/a.ics"
    assert seen[0].headers["Host"] == "cal.example"
    assert seen[0].extensions["sni_hostname"] == "cal.example"


@pytest.mark.parametrize(
    ("link", "address"),
    [
        ("http://cal.example/a.ics", "8.8.8.8"),  # not encrypted
        ("https://cal.example:5432/", "8.8.8.8"),  # another port
        ("https://cal.example/", "169.254.169.254"),  # the cloud's own passwords
        ("https://cal.example/", "10.0.0.5"),
        ("https://cal.example/", "127.0.0.1"),
        ("https://cal.example/", "::1"),
        ("file:///etc/passwd", "8.8.8.8"),
        ("nonsense", "8.8.8.8"),
    ],
)
def test_links_that_reach_inside_are_refused(link: str, address: str) -> None:
    seen: list[httpx2.Request] = []
    with pytest.raises(BadLink):
        fetch_calendar(link, web(seen), lambda _: [address])
    assert seen == []  # nothing was sent


def test_a_redirect_or_a_huge_file_is_refused() -> None:
    for client in (web([], 302), web([], 200, b"x" * 2_000_000)):
        with pytest.raises(BadLink):
            fetch_calendar("https://cal.example/", client, lambda _: ["8.8.8.8"])


# --- Suggestions ---


class FakeClaude:
    def __init__(self, answer: JudgedList | None) -> None:
        self.answer = answer

    def ask(self, *args: object) -> JudgedList:
        if self.answer is None:
            raise ClaudeUnavailable("down")
        return self.answer


def test_claude_points_at_numbers_so_it_cant_invent_an_event() -> None:
    events = [CalendarEvent(title, MONDAY) for title in ("PT 7am", "Standup")]
    found = group(events, LA)
    answer = JudgedList(
        events=[Judged(number=0, is_habit=True), Judged(number=99, is_habit=True)]
    )
    judged = by_claude(FakeClaude(answer), uuid4(), found)  # type: ignore[arg-type]
    assert [c.is_habit for c in judged] == [True, False]


def test_without_claude_the_rules_still_help() -> None:
    events = [CalendarEvent(title, MONDAY) for title in ("Gym w/ Sam", "Standup")]
    judged = by_claude(FakeClaude(None), uuid4(), group(events, LA))  # type: ignore[arg-type]
    assert [c.is_habit for c in judged] == [True, False]


@pytest.fixture
def file() -> Iterator[dict[str, bytes]]:
    soon = (utc_now() + timedelta(days=2)).strftime("%Y%m%dT%H%M%SZ")
    yield {
        "file": ics(f"SUMMARY:Gym\nDTSTART:{soon}", f"SUMMARY:Dentist\nDTSTART:{soon}")
    }


def test_nothing_is_created_and_added_ones_say_so(
    alice: TestClient, file: dict[str, bytes]
) -> None:
    url = "/calendar/suggestions"
    found = alice.post(url, files=file).json()
    assert [(s["title"], s["is_habit"], s["added"]) for s in found] == [
        ("Gym", True, False),
        ("Dentist", False, False),
    ]
    assert alice.get("/quests").json()["items"] == []
    alice.post("/quests", json={"title": "gym", "days_of_week": [1]})
    assert alice.post(url, files=file).json()[0]["added"] is True
    assert alice.post(url).json()["error"]["code"] == "bad_calendar"


def test_logged_out_is_a_401(client: TestClient, file: dict[str, bytes]) -> None:
    assert client.post("/calendar/suggestions", files=file).status_code == 401
