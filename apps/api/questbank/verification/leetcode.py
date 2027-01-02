"""The only file that knows what LeetCode's answers look like."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import lru_cache
from typing import Any, Protocol

import httpx2

from questbank.errors import AppError
from questbank.quests.domain import local_day


@dataclass(frozen=True)
class Solved:
    slug: str
    solved_at: datetime


class LeetCodeUnavailable(AppError):
    status_code = 503
    code = "leetcode_unavailable"
    message = "LeetCode isn't answering. We'll keep asking, so you won't lose the day"


class LeetCodeClient(Protocol):
    def exists(self, username: str) -> bool: ...
    def recent_solved(self, username: str) -> list[Solved]: ...


QUERY = """query recent($username: String!, $limit: Int!) {
  recentAcSubmissionList(username: $username, limit: $limit) { titleSlug timestamp }
}"""


USER_QUERY = """query user($username: String!) {
  matchedUser(username: $username) { username }
}"""


class HttpLeetCodeClient:
    """An unofficial endpoint: it can change or vanish, so it stays in here."""

    def __init__(self, http: httpx2.Client) -> None:
        self._http = http

    def exists(self, username: str) -> bool:
        return self._ask(USER_QUERY, username=username)["matchedUser"] is not None

    def recent_solved(self, username: str) -> list[Solved]:
        try:
            return [
                Solved(r["titleSlug"], datetime.fromtimestamp(int(r["timestamp"]), UTC))
                for r in self._ask(QUERY, username=username, limit=20)[
                    "recentAcSubmissionList"
                ]
            ]
        except (KeyError, TypeError, ValueError) as exc:
            raise LeetCodeUnavailable() from exc

    def _ask(self, query: str, **variables: object) -> dict[str, Any]:
        body = {"query": query, "variables": variables}
        try:
            response = self._http.post(
                "https://leetcode.com/graphql", json=body, timeout=5
            )
            response.raise_for_status()
            return dict(response.json()["data"])
        except (httpx2.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise LeetCodeUnavailable() from exc


def solved_on(solved: Iterable[Solved], day: date, timezone: str) -> list[Solved]:
    """One per problem: solving the same one twice counts once."""
    first = {
        s.slug: s
        for s in sorted(solved, key=lambda s: s.solved_at, reverse=True)
        if local_day(s.solved_at, timezone) == day
    }
    return sorted(first.values(), key=lambda s: s.solved_at)


@lru_cache
def get_leetcode() -> LeetCodeClient:
    return HttpLeetCodeClient(httpx2.Client())
