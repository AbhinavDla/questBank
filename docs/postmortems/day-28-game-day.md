# Game day: one of two API copies is killed under load

Day 28 of the plan. Practice, on a development machine, with the setup in `infra/game-day`.
Impact: no failed requests out of 1,647. About 20 reads took one second longer.

## What we expected

Some failed requests in the first seconds, and nobody logged out.

## Timeline (seconds after the start of the load, 100 users)

| Time | What happened |
| --- | --- |
| 18 | `docker kill` on the first copy. SIGKILL, so it can't finish anything |
| 18 | Five requests break on it. The load balancer sends each of them to the other copy |
| 20 | Eleven more wait one second for a machine that isn't there, then go to the other copy |
| 25 to 27 | Three more: every few seconds the load balancer tries the dead copy again |
| 28 | The first copy is back |
| 37 | The second copy gets a polite stop (SIGTERM). It finishes its requests, and nobody notices |

## Why it went well

- No copy keeps anything that another one lacks. Sessions are in Postgres.
- The load balancer repeats a *read* that broke. Only reads, because a repeated check-in could count
  twice, and nginx can't know how far the first try got.
- All the requests in the test were reads, apart from the logins at the start. A check-in at the
  wrong moment would have failed once. Trying again is safe: nothing was committed, and money moves
  only once per key.

## What we learned

- The slow part was waiting for a dead machine, not the failover itself. `proxy_connect_timeout 1s`
  limits that. With nginx's normal 60 seconds, people would have left.
- One copy carried 34 requests per second without trouble, so two copies are for safety, not speed.

## What to do next

- [ ] The same on AWS, where the load balancer needs two failed health checks to notice
- [ ] Stop the worker for 15 minutes, and see if an alarm on `oldest_job_seconds` fires
- [ ] Revoke the Claude key for a minute, and check that only photo checks wait (after Day 30)
