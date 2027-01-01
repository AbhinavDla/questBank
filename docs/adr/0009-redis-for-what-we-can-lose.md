# 0009: Redis, only for what we can afford to lose

Status: accepted

## Context

With several API copies, a rate limit must be counted in one shared place. And `GET /me/stats` reads
a user's whole past, though the answer rarely changes.

## Decision

Redis holds rate limits and cached numbers. Both may vanish at any time. If Redis is down, reads go
to Postgres and limits are off for a while. Balances and task states are never cached.

A cached value has a time limit, and a job clears it after a change is committed.

## Alternatives

- **Postgres for everything.** It would do at our size. The login limiter stays there, because it
  protects accounts and must not fail open. Counting every request there would be a write per read.
- **Memory of each API copy.** Free and fast, but every copy counts on its own, so a limit of 5
  becomes 5 per copy.

## Consequences

- Plus: one limit for all copies, and less work for Postgres.
- Minus: one more thing to run, and a cached number can be a second or two old.
