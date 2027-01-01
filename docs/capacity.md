# Capacity and targets

## How much load, roughly

The question: a million users, 70% of them check in between 6 and 9 in the morning, with about
10 requests each.

| Step | Arithmetic | Result |
| --- | --- | --- |
| Requests in the window | 1,000,000 x 0.7 x 10 | 7 million |
| Average | 7,000,000 / 10,800 s | about 650 per second |
| Peak, three times that | 650 x 3 | about 2,000 per second |
| API processes at 60 per second each ([measured](perf.md)) | 2,000 / 60 | about 33 |
| New rows in `quest_occurrences`, 3 tasks each | 1,000,000 x 3 | 3 million per day |
| Photos kept for 30 days, 300 KB each | 700,000 x 300 KB x 30 | about 6.3 TB |

QuestBank has a handful of users, so one container is plenty. The table shows what would give way
first: the API (add copies), then the size of the occurrences table (split it by month).

## Targets (SLOs)

| We promise | What we may miss each month |
| --- | --- |
| 99.5% of API requests succeed | 0.5%, or 3.6 hours of full outage |
| 95% of `GET /today` under 300 ms | 1 in 20 may be slower |
| 99% of missed days settled by 03:30 local time | 1 in 100 may be late |

While there's budget left, ship features. When it's used up, work on reliability first.

## Is anything kept in one server's memory?

Any copy of the API must be able to answer any request.

| What | Where it lives | Safe with two copies? |
| --- | --- | --- |
| Login sessions, failed logins | Postgres | Yes |
| Settings, verifiers, the dummy password hash | Memory, never changes | Yes |
| The nightly settlement job | The worker. With two workers, a lock in Postgres picks one scheduler | Yes |
| Rate limits and cached numbers | Redis. Without it, no limits and no cache, but right answers | Yes |
| Uploaded photos | S3. On a laptop: a folder, which only works with one machine | Yes |
