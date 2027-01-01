# QuestBank

A habit app: put money or screen time at stake, and earn it back by doing what you planned.
The money is pretend. The ledger behind it is not.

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

## Changing the API

The web app's types come from the API. After a change to a route or a schema, run these two and
commit the result. A test and CI fail if you forget.

```bash
cd apps/api && uv run python -m questbank.export_openapi > ../web/openapi.json
cd ../web && npm run gen:api
```

In Windows PowerShell 5, `>` writes UTF-16. Use PowerShell 7, or `| Out-File -Encoding utf8NoBOM`.

## More

- What it does: [docs/prd.md](docs/prd.md)
- How it's built: [docs/architecture/architecture.md](docs/architecture/architecture.md)
- Why it's built that way: [docs/adr](docs/adr)
- Where it runs: [docs/infra.md](docs/infra.md), and when it breaks: [docs/runbook.md](docs/runbook.md)
