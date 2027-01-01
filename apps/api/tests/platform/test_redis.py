"""Needs Redis, like the other tests need Postgres: docker compose up -d redis."""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy.orm import Session

from questbank.cache import InMemoryCache, RedisCache, cached, get_cache
from questbank.errors import TooManyAttempts
from questbank.identity.dependencies import request_limit
from questbank.identity.repository import UserRepository
from questbank.identity.service import utc_now
from questbank.main import app
from questbank.quests.stats import forget_stats
from questbank.rate_limit import RateLimiter

URL = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")


@pytest.fixture
def redis() -> Iterator[Redis]:
    client = Redis.from_url(URL)
    client.flushdb()
    yield client
    client.flushdb()


@pytest.fixture
def dead() -> Redis:
    return Redis.from_url("redis://localhost:1", socket_connect_timeout=0.1)


def test_second_read_does_not_load_again() -> None:
    cache, loads = InMemoryCache(), []

    def load() -> dict[str, int]:
        loads.append(1)
        return {"percent": 80}

    for _ in range(2):
        assert cached(cache, "stats:1", 60, load) == {"percent": 80}
    assert len(loads) == 1


def test_redis_cache_round_trip(redis: Redis) -> None:
    cache = RedisCache(redis)
    cache.set("k", {"a": 1}, 60)
    assert cache.get("k") == {"a": 1}
    assert 54 <= int(redis.ttl("k")) <= 66
    cache.delete("k")
    assert cache.get("k") is None


def test_requests_survive_redis_being_down(dead: Redis) -> None:
    assert cached(RedisCache(dead), "k", 60, lambda: "fresh") == "fresh"
    RateLimiter(dead, "test", 1, 60).enforce("somebody")


def test_two_servers_share_one_limit(redis: Redis) -> None:
    now = 1000.0
    a, b = (RateLimiter(redis, "test", 5, 900, lambda: now) for _ in range(2))
    allowed = [server.hit("alice") for server in (a, b) * 2]
    assert allowed + [a.hit("alice")] == [0] * 5
    assert b.hit("alice") == 900
    assert b.hit("bob") == 0  # each person has their own count
    now += 901
    assert b.hit("alice") == 0


def test_over_the_limit_is_a_429_with_a_time(redis: Redis, alice: TestClient) -> None:
    app.dependency_overrides[request_limit] = lambda: RateLimiter(redis, "t", 1, 60)
    assert alice.get("/me").status_code == 200
    refused = alice.get("/me")
    assert refused.status_code == 429
    assert 0 < int(refused.headers["Retry-After"]) <= 60


def test_stats_are_cached_until_something_changes(
    alice: TestClient, session: Session
) -> None:
    cache = InMemoryCache()
    app.dependency_overrides[get_cache] = lambda: cache
    alice.post("/quests", json={"title": "Meditate", "days_of_week": [*range(1, 8)]})
    task = alice.get("/today").json()["occurrences"][0]
    assert alice.get("/me/stats").json()["today_percent"] is None
    alice.post(f"/occurrences/{task['id']}/honor", json={"sentence": "Ten minutes"})
    assert alice.get("/me/stats").json()["today_percent"] is None  # a little old

    user = UserRepository(session).get_by_email("alice@example.com")
    assert user is not None
    forget_stats(session, cache, user.id, utc_now())  # what the worker does
    assert alice.get("/me/stats").json()["today_percent"] == 100


def test_the_limiter_says_no_in_our_own_words(redis: Redis) -> None:
    limiter = RateLimiter(redis, "test", 1, 60)
    limiter.enforce("alice")
    with pytest.raises(TooManyAttempts):
        limiter.enforce("alice")
