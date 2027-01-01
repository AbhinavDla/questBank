# QuestBank

A habit app: put money or screen time at stake, and earn it back by proving that you did what you
planned. The money is pretend. The ledger behind it is not.

![Today with two open tasks, the money screen with a running pledge, and the progress screen](docs/demo.png)

It isn't online yet. [Run it](#run-it) yourself, and log in as `demo@example.com`.

## Worth a look

- **Money moves exactly once.** A [double-entry ledger](apps/api/questbank/ledger) in Postgres with
  idempotency keys, row locks and a trigger that refuses every change. Tests
  [pay one share from two threads at once](apps/api/tests/ledger/test_repository.py), and
  [split random amounts](apps/api/tests/ledger/test_policy.py) to look for a lost cent.
- **Photos as proof.** A one-time code, a place, and a check by Claude in a
  [worker](apps/api/questbank/jobs) that retries. The [threat model](docs/security/threat-model.md)
  says which cheats it stops, and which it doesn't.
- **It was broken on purpose.** The first [load test](docs/perf.md) froze it at 0% CPU. The
  [game day](docs/postmortems/2027-01-19-game-day.md) killed a copy and the cache while people used it.
- **Every task type has a helper:** [gym, internships, cooking, and AI for the rest](docs/specs/helpers.md).

## Run it

You need Docker, and Node 24 for the web app.

```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
docker compose up --build     # database, tables, worker, and http://localhost:8000/docs
```

In a second terminal:

```bash
docker compose exec api python -m questbank.seed    # optional: a demo user with history
cd apps/web
npm install
npm run dev                                         # the app, on http://localhost:5173
```

## Test it

```bash
cd apps/api && uv run pytest                                 # the API, against a real Postgres
cd ../web && npm test && npx playwright install chromium     # the screens
npm run test:e2e                                             # stories in a browser, app running
```

The browser tests follow the [personas](docs/personas.md): David locks $70, Sam never sees an
amount, a friend joins a group by its link.

## Changing the API

The web app's types come from the API. After a change to a route or a schema, run these two and
commit the result. A test and CI fail if you forget.

```bash
cd apps/api && uv run python -m questbank.export_openapi > ../web/openapi.json
cd ../web && npm run gen:api
```

In Windows PowerShell 5, `>` writes UTF-16. Use PowerShell 7, or `| Out-File -Encoding utf8NoBOM`.

## Ask Claude about your day

[`tools/mcp`](tools/mcp/server.py) is a small MCP server with one tool that only reads. Log in on
the web app, copy the value of the `session` cookie from the browser's developer tools, and:

```bash
claude mcp add questbank --env QUESTBANK_URL=http://localhost:8000 \
  --env QUESTBANK_SESSION=... -- uv --directory tools/mcp run server.py
```

In PowerShell, write it on one line without the `\`. The cookie is as good as your password:
don't share it, and log out to end it.

## Limits, and what comes next

- A web app can't block other apps. The screen-time limit is a promise you set on your phone.
- A photo's position can be faked with developer tools. It's one layer of several.
- The photo check has [an eval](docs/evals.md) that hasn't been run with real photos yet.
- No email: so no password reset, and sign-up tells you if an address is taken.
- Next: put it online ([docs/infra.md](docs/infra.md)), then reminders.

## More

- What it does: [docs/prd.md](docs/prd.md)
- How it's built: [docs/architecture/architecture.md](docs/architecture/architecture.md)
- Why it's built that way: [docs/adr](docs/adr)
- Where it runs: [docs/infra.md](docs/infra.md), and when it breaks: [docs/runbook.md](docs/runbook.md)
