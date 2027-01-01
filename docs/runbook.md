# Runbook

What to do when something is wrong. Short steps, because you'll read this under stress.
Stop the damage first. Find the cause afterwards.

## Which alarms, and what each one means

| Alarm | Probably | First step |
| --- | --- | --- |
| More than 1% of requests fail for 5 minutes | A bad release, or the database is away | Roll back, then look |
| 95% slower than 300 ms for 10 minutes | Waiting for database connections | Compare CPU with the time requests take |
| `jobs_dead` above 0 | One job failed five times | Read its `last_error`, see below |
| `oldest_job_seconds` above 600 | The worker is down | Look at the worker's logs, restart it |

The last two come from the worker itself, as a log line every minute. If that line stops coming, the
worker is down as well, so let the alarm treat missing data as bad.

A dead job, and how to try it again after the cause is fixed:

```sql
SELECT id, kind, payload, last_error FROM jobs WHERE status = 'dead';
UPDATE jobs SET status = 'ready', attempts = 0, run_at = now() WHERE id = '...';
```

## The first five minutes of an alarm

The mail says which number, and for which environment. Write down the time, decide if users are hurt,
and if they are, roll back before you understand it.

## After every release

Run the smoke test against the real address. It logs in with a test account and only reads:
`WEB_URL=https://<web> SMOKE_EMAIL=... SMOKE_PASSWORD=... npx playwright test smoke` in `apps/web`.
(In PowerShell, set the three with `$env:NAME = "..."` first.) Then watch the alarms for 15 minutes.
Roll back at once if login fails or more than 1% of requests do.

## Roll back production

1. Find the last good commit: GitHub, Actions, Deploy, the last green production run.
2. Re-run its production job and approve it. The image is still in ECR, so nothing is rebuilt.
3. Check `https://<api>/health/ready`, then log in from a phone.
4. Tell people, and open an issue with the bad commit.

The database is **not** rolled back. If the bad release had a migration, read the next part.

## A bad migration

- **It failed halfway.** Postgres undoes a failed migration as a whole, and the deploy stopped
  before the new code. Nothing to do for users. Fix it in a new PR.
- **It worked, but the new code is bad.** Roll the code back as above. This is safe because every
  migration must also work with the code before it (expand first, contract in a later release).
- **It dropped something the old code needs.** Don't roll back. Add it again in a new migration.

## Restore the database

Two numbers to know. **RPO**, how much data we may lose: about a minute, because Neon keeps the
full history of changes. **RTO**, how long it takes: aim for 30 minutes. Practise this on staging
every few months, and write the time you needed into the table.

1. In Neon, make a new branch of the database from just before the accident.
2. Is the money right? Point `DATABASE_URL` at the new branch and run
   `uv run python -m questbank.check_ledger`. It must say "Every transaction adds up to zero".
3. Put the new branch's addresses into `DATABASE_URL` and `DIRECT_DATABASE_URL` in Parameter Store.
4. Re-run the last deploy, so the containers read the new address.

| Date | Where | Time needed | What went wrong |
| --- | --- | --- | --- |
| | staging | | |

## Change a big table without stopping it

- A new index: `CREATE INDEX CONCURRENTLY`. `69069320e08b_index_open_occurrences.py` shows how.
- A new required column takes three releases: add it as optional and write it, fill the old rows in
  small batches, then make it required.

## Find one request

Ask for the request ID on the error screen. In CloudWatch Logs Insights:

```text
fields @timestamp, method, path, status, ms
| filter request_id = "the ID"
```
