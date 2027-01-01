# Runbook

What to do when something is wrong. Short steps, because you'll read this under stress.
Stop the damage first. Find the cause afterwards.

## Roll back production

1. Find the last good commit: GitHub, Actions, Deploy, the last green production run.
2. Re-run its production job and approve it. The image is still in ECR, so nothing is rebuilt.
3. Check `https://<api>/health`, then log in from a phone.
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
