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

## Find one request

Ask for the request ID on the error screen. In CloudWatch Logs Insights:

```text
fields @timestamp, method, path, status, ms
| filter request_id = "the ID"
```
