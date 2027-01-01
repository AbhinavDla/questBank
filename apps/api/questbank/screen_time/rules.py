"""The second stake, in plain Python: yesterday decides about today."""

from dataclasses import dataclass

from questbank.quests.domain import percent

LIMITED = ("social", "video", "games")
NEVER_LIMITED = ("calls", "messages", "maps", "school", "health", "banking")


@dataclass(frozen=True)
class DayResult:
    scheduled: int  # frozen and excused tasks are not counted
    completed: int

    @property
    def percent(self) -> int:
        return percent(self.completed, self.scheduled)


def limit_after(yesterday: DayResult, hardcore: bool = False) -> int | None:
    """Entertainment minutes allowed today. None means unlimited."""
    if yesterday.percent == 100:
        return None
    if yesterday.percent >= 50:
        return 60
    return 15 if hardcore else 30


def is_lifted(today: DayResult, open_makeups: int) -> bool:
    """The limit ends the moment today and yesterday's makeups are all done."""
    return today.percent == 100 and open_makeups == 0
