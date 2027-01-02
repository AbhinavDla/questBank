"""The focus timer's rules. It counts the time that we saw, never what a phone says."""

from collections.abc import Sequence
from datetime import datetime, timedelta
from secrets import randbelow
from uuid import UUID

from questbank.verification.models import TimerRunRow

AWAY = timedelta(minutes=2)  # silent for longer than this, and it doesn't count
TO_ANSWER = timedelta(seconds=60)
SLOW_UPLOAD = timedelta(seconds=10)
SHORT = 10  # minutes. Anything shorter isn't worth two photos


def start(occurrence_id: UUID, minutes: Sequence[int], now: datetime) -> TimerRunRow:
    return TimerRunRow(
        occurrence_id=occurrence_id,
        seen_at=now,
        counted_seconds=0,
        photo_moments=photo_moments(minutes),
        photos_taken=0,
    )


def photo_moments(minutes: Sequence[int]) -> list[int]:
    """Two moments in each task, in seconds from the start. Nobody can know them."""
    moments: list[int] = []
    begin = 0
    for needed in (60 * m for m in minutes):
        if needed >= SHORT * 60:
            for first, last in ((10, 45), (55, 90)):  # percent of the way
                lucky = first + randbelow(last - first + 1)
                moments.append(begin + needed * lucky // 100)
        begin += needed
    return moments


def tick(run: TimerRunRow, now: datetime) -> bool:
    """The phone said "still here". False: a photo is overdue, so the run is over."""
    if run.photo_due_at and now > run.photo_due_at + SLOW_UPLOAD:
        return False
    silence = now - run.seen_at
    if silence <= AWAY:  # longer: it was paused, and goes on from here
        run.counted_seconds += int(silence.total_seconds())
    run.seen_at = now
    ahead = run.photo_moments[run.photos_taken :]
    if ahead and run.counted_seconds >= ahead[0] and run.photo_due_at is None:
        run.photo_due_at = now + TO_ANSWER  # asked only while somebody is there
    return True
