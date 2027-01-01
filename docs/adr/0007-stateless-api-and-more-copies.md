# 0007: A stateless API, and more copies when we need them

Status: accepted

## Context

One API process handles about 60 requests per second ([perf.md](../perf.md)). Our real traffic is
far below that. But with a single container, a crash or a deploy is an outage.

## Decision

The API keeps nothing in its own memory that changes. So any copy can answer any request, and we can
run two or more behind a load balancer. Postgres grows the other way: one machine, made bigger.

## Alternatives

- **One bigger server.** Simpler, and enough for a long time. But it's still one thing that can fail.
- **Sticky sessions** (each user always gets the same server). Then memory would be fine, but losing
  a server loses its users' state, and the load is uneven.

## Consequences

- Plus: a lost container is a non-event, and deploys need no downtime.
- Minus: more parts to run (a load balancer, later a worker and Redis), and a higher minimum bill.
- Minus: every new feature has to answer the question "what if another copy gets the next request?"
- Each copy opens up to 10 database connections, so copies x 10 must stay below Postgres' limit.
- Honest note: we don't need this for the load. We do it to survive a crash, and to learn it.
