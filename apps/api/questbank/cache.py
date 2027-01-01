import json
import logging
import random
from collections.abc import Callable
from functools import lru_cache
from typing import Annotated, Any, Protocol

from fastapi import Depends
from redis import Redis
from redis.exceptions import RedisError

from questbank.settings import get_settings

log = logging.getLogger("questbank.cache")


class Cache(Protocol):
    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any, ttl_seconds: int) -> None: ...
    def delete(self, key: str) -> None: ...


class NoCache:
    """Used when REDIS_URL isn't set. Everything works, a little slower."""

    def get(self, key: str) -> Any | None:
        return None

    def set(self, key: str, value: Any, ttl_seconds: int) -> None: ...

    def delete(self, key: str) -> None: ...


class InMemoryCache:
    """For tests."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    def get(self, key: str) -> Any | None:
        return self._data.get(key)

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._data[key] = value

    def delete(self, key: str) -> None:
        self._data.pop(key, None)


class RedisCache:
    """Fails open: a broken cache makes us slower, never wrong or down."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    def get(self, key: str) -> Any | None:
        try:
            raw = self._redis.get(key)
        except RedisError:
            log.warning("cache read failed")
            return None
        return json.loads(raw) if isinstance(raw, str | bytes) else None

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        jittered = int(ttl_seconds * random.uniform(0.9, 1.1))
        try:
            self._redis.set(key, json.dumps(value), ex=max(1, jittered))
        except RedisError:
            log.warning("cache write failed")

    def delete(self, key: str) -> None:
        try:
            self._redis.delete(key)
        except RedisError:
            log.warning("cache delete failed")


def cached[T](cache: Cache, key: str, ttl_seconds: int, load: Callable[[], T]) -> T:
    """Cache-aside: look, load on a miss, then remember."""
    hit = cache.get(key)
    if hit is not None:
        return hit  # type: ignore[no-any-return]
    value = load()
    cache.set(key, value, ttl_seconds)
    return value


@lru_cache
def get_redis() -> Redis | None:
    url = get_settings().redis_url
    if url is None:
        return None
    # Short timeouts: a slow cache must not make the app slow
    return Redis.from_url(url, socket_connect_timeout=0.2, socket_timeout=0.2)


@lru_cache
def get_cache() -> Cache:
    redis = get_redis()
    return RedisCache(redis) if redis else NoCache()


CacheDep = Annotated[Cache, Depends(get_cache)]
