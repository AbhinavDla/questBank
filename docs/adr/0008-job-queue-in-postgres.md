# 0008: Background jobs live in a Postgres table

Status: accepted

## Context

Some work is too slow for a request (asking Claude about a photo takes seconds), and some has no
request at all (closing each day at 03:00). It must survive a restart, and it must not run inside
the API, because every copy of the API would do it again.

## Decision

A table `jobs`, and a second program from the same image: `python -m questbank.worker`. A worker
takes one job with `FOR UPDATE SKIP LOCKED`, so two workers never take the same one. A job is saved
in the same transaction as the change that needs it, so there's never one without the other.

Every handler must be safe to run twice. A worker can die after the work and before the "done".

## Alternatives

- **Redis with Celery or RQ.** Faster, and made for this. But it's a second place for data, so a
  crash between "saved in Postgres" and "sent to Redis" loses a job. Fixing that needs an outbox
  table, which is our jobs table again.
- **SQS.** Nothing to run ourselves, and endless room. The same gap, and it's hard to run on a laptop.
- **FastAPI's `BackgroundTasks`.** No new parts, but a restart loses every task that was waiting.

## Consequences

- Plus: one thing less to run, and we can look at the queue with plain SQL.
- Minus: an idle worker asks the database once per second.
- Minus: this is fine up to some hundreds of jobs per second, then we'd move to a real queue.
