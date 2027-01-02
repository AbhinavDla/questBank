# Is it ready?

Read before each release. Every line needs proof, and "I think so" isn't proof. Last time:
Day 40 of the plan, before 1.0.

| Area | | Evidence, or what is missing |
| --- | --- | --- |
| Tests | ✓ | CI: API tests on a real Postgres, screen tests, and the personas in a browser |
| Login needed | ✓ | `tests/test_every_route.py` asks every route without a session |
| Not yours | ✓ | A test with Bob in every area: quests, pledges, photos, sets, applications, groups |
| Money | ✓ | Two threads at once, random splits, and `python -m questbank.check_ledger` |
| Limits | ✓ | Login, photos, AI calls, joining groups, and 240 requests a minute for everything |
| Headers and CSP | ✓ | `tests/platform`, and `apps/web/public/_headers`. Check with `curl -I` after the first deploy |
| Secrets | ✓ | None in the code, and none in the git history (searched for the usual shapes of keys) |
| Privacy | ✓ | `tests/privacy`: export, delete, and a search through all tables for what is left |
| Photos | ✓ | Deleted after 30 days by the `tidy` job, and with the account |
| Load | partly | [perf.md](perf.md): fine at 100 people on a laptop. Not measured on AWS |
| Dependencies | partly | One hole in Pillow without a fix, in a part we never call. Four in npm packages that only run during the build. Look again by 2027-03-01 |
| Photo check | ✗ | The eval exists, and hasn't run with real photos ([evals.md](evals.md)) |
| Least privilege | ✗ | One small role per job in `infra/terraform`, tested against a pretend AWS, never applied |
| Backup | ✗ | Steps in the [runbook](runbook.md), never practised |
| Alarms | ✗ | Written in Terraform, don't exist yet |
| Rollback | ✗ | Steps in the runbook, never practised |
| Mail, Google, reminders | ✗ | Tested with stand-ins only. Steps in [setup.md](setup.md), then try each one for real |
| Cost | ✗ | A budget alarm is in Terraform, not applied |

**Decision:** good enough to use by yourself and to show to somebody. Not for strangers until every ✗
has a date and a proof. All of them need an account or a key, and none needs new code.

## On the day

1. Merge, let staging run, try the smoke test there.
2. Approve production. Smoke test again. Watch the alarms for 15 minutes.
3. Roll back without discussion if login fails, or more than 1% of requests do.
4. Only now: `git tag -a v1.0.0 -m "QuestBank 1.0"`, push the tag, and name the release in
   [CHANGELOG.md](../CHANGELOG.md). A tag says "this one was good", so it comes last.
