# Load tests

One row per run. Change one thing between runs, and write one sentence about the limit. The user
in the test logs in, then opens Today five times for each look at the ledger, with 1 to 5 seconds
between taps. How to run it: `apps/api/loadtests/locustfile.py`.

These runs: one API process on a 4-core development machine, with Postgres on the same machine.
They show what breaks first. They don't say what a 0.25 CPU container on AWS can do.

| Date | Change | Users | Requests/s | p50 | p95 | p99 | Errors | What limited it |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Jan 15 | before any fix | 200 | 0 | | | | all timed out | A deadlock, see below |
| Jan 15 | one turn per connection, two hashes at a time | 100 | 34 | 17 ms | 80 ms | 220 ms | 0% | Nothing. 35% of one core |
| Jan 15 | the same | 300 | 81 | 650 ms | 2,000 ms | 2,300 ms | 0% | The CPU: Python uses one core per process |

So one process is comfortable up to about 60 requests per second. More needs a second process or
container, and [ADR 0007](adr/0007-stateless-api-and-more-copies.md) says what that takes.

## What the first run found

With 200 people, the API stopped answering, at 0% CPU. FastAPI runs our code in 40 threads, and one
request needs several threads, one after the other. It kept its database connection in between. Soon
all 15 connections belonged to requests that waited for a thread, and all 40 threads waited for a
connection. Nobody could move for 30 seconds.

- **Fix:** a request waits for its turn *before* it takes a thread (`get_session` in
  `questbank/db.py`). There are fewer turns than connections, so a thread never waits for one.
- **Test:** `tests/platform/test_under_load.py` does the same with two connections.
- **Also:** hashing a password takes 64 MB and all cores. Forty at once would have needed 2.5 GB, so
  now it's two at a time. That gives about 20 logins per second here, and far fewer on a small
  container. People log in once every 30 days, so this is enough.

## Queries on half a million rows

504,000 occurrences: 2,000 users with 3 daily quests, 84 days, the last 14 still to come.

| Query | Before | After | What helped |
| --- | --- | --- | --- |
| Settlement: which days are over? | 62 ms, reads all 504,000 rows | 43 ms, then 7.5 ms | See below |
| Today, for one user | 0.06 ms | | Nothing to do. The index behind `UNIQUE (quest_id, local_date)` already fits |

Settlement took two steps. The partial index on open days alone saved little, because "is this day
over?" depends on each user's time zone. So Postgres still had to read every open day, and most of
those are in the future. The second step tells it something that is true for everyone: no place on
earth is more than 14 hours ahead of UTC. Now the index can skip the future. It's small, too: 0.6 MB,
next to 28 MB for the full one.
