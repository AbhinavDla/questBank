import logging
import time
from collections.abc import Callable
from uuid import uuid4

from redis import Redis
from redis.exceptions import RedisError

from questbank.errors import TooManyAttempts

log = logging.getLogger("questbank.limits")

# One script = one atomic step. Four separate commands would let two servers
# both see "4 so far" and both allow the fifth.
_SLIDING_WINDOW = """
local key, now, window = KEYS[1], tonumber(ARGV[1]), tonumber(ARGV[2])
local limit, member = tonumber(ARGV[3]), ARGV[4]
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
if redis.call('ZCARD', key) >= limit then
  local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
  return math.ceil(oldest[2] + window - now)
end
redis.call('ZADD', key, now, member)
redis.call('EXPIRE', key, window)
return 0
"""


class RateLimiter:
    """At most `limit` hits per key in any stretch of `window_seconds`."""

    def __init__(
        self,
        redis: Redis | None,
        name: str,
        limit: int,
        window_seconds: int,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._script = redis.register_script(_SLIDING_WINDOW) if redis else None
        self._name = name
        self._limit = limit
        self._window = window_seconds
        self._clock = clock

    def hit(self, key: str) -> int:
        """0 if allowed, otherwise the seconds to wait."""
        if self._script is None:
            return 0  # no Redis, no limits: local development
        args: list[str | float] = [
            self._clock(),
            self._window,
            self._limit,
            str(uuid4()),
        ]
        return int(self._script(keys=[f"limit:{self._name}:{key}"], args=args))

    def enforce(self, key: str) -> None:
        """429 when over the limit. Without Redis, people still get in."""
        try:
            wait = self.hit(key)
        except RedisError:
            log.warning("rate limit skipped")
            return
        if wait:
            raise TooManyAttempts(headers={"Retry-After": str(wait)})
