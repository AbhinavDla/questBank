# QuestBank

## What this is
A habit app: users put something at stake (a money pledge, screen time, or both) and earn it
back by completing verified daily tasks. Each task type has a built-in helper (gym, internships,
cooking, and an AI helper for everything else). Also friend groups with leaderboards.
This is a learning project: I write the feature code myself.

## How Claude should help me
- Explain and review. Don't write feature code unless I explicitly ask.
- When I'm stuck, give a hint first. Give the answer only if I ask again.
- Point out missing tests and security problems.

## Stack
- apps/api: Python 3.13, FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL, pytest
- apps/web: React, TypeScript, Vite, TanStack Query, Tailwind, Vitest
- Docker Compose for local development

## Commands
Run the whole app from the repo root (added on Day 9):
- First time: `cp .env.example .env` (Windows PowerShell: `Copy-Item .env.example .env`)
- Start: `docker compose up --build` (API on http://localhost:8000/docs)
- Logs: `docker compose logs -f api`
- Stop: `docker compose down` (add `-v` to also delete the database)
- Demo user with history: `docker compose exec api python -m questbank.seed`

Run Python commands from apps/api (added on Day 7):
- Install: `uv sync`
- Tests: `uv run pytest`
- Lint and format: `uv run ruff check .` and `uv run ruff format .`
- Types: `uv run mypy questbank tests`
- New migration: `uv run alembic revision --autogenerate -m "..."`, read it, then `uv run alembic upgrade head`
- Is the money right? `uv run python -m questbank.check_ledger`

Run web commands from apps/web (Node 24):
- Start: `npm install`, then `npm run dev` (http://localhost:5173)
- Tests: `npm test`. Stories in a browser, with the app running: `npm run test:e2e`
- Lint and types: `npm run lint` and `npm run typecheck`
- After a change to a route or schema: see "Changing the API" in README.md

Terraform, from infra/terraform (no AWS account needed): `terraform fmt -recursive`, `terraform validate`, `terraform test`

## Conventions
- Money is integer cents, never floats.
- Times are stored in UTC; convert to the user's time zone only for display and day boundaries.
- Branches: feat/<ticket number>-<short-name>. Commits: Conventional Commits.
- Every endpoint has tests for success, 401 (not logged in) and 403 (not in your allowed permissions).
- Ledger rows are never edited or deleted. Every money change is a balanced transaction
  with an idempotency key.
- A new table needs a line in questbank/privacy/rules.py: whose rows, and what happens when they leave.
- main is protected: every change goes through a PR. A PR closes its issue with `Closes #<n>`.

## Domain words
- Pledge: money locked for a period, earned back by completing tasks.
- Stake: what's at risk if you miss: money, screen time, or both.
- Occurrence: one task on one local day.
- Makeup: yesterday's missed task, carried over one day only, merged into today by its task type.
- at_risk: a missed share held for one day; refunded if the makeup is done, forfeited if not.
- Rollover: forfeited money, always added to the next money pledge. No deadline and no limit on repeats.
- Freeze day: a day declared in advance that counts as neither done nor missed.
- Helper: the built-in assistant for a task type (gym, internships, cooking, AI fallback).

## Where things are
Work tracking:
- Board (sprints and points): <https://github.com/users/AbhinavDla/projects/3>
- Issues: one per ticket, titled [STORY-ID] where it comes from a story. Milestones M0 to M7 match docs/roadmap.md.

Requirements (Day 2):
- Product overview, goals, scope and feature map: docs/prd.md
- Personas and their end-to-end scenarios: docs/personas.md
- User stories with acceptance criteria, all areas: docs/stories.md. Story IDs like PL-3 are stable.

Design:
- API design: docs/api.md
- Architecture, C4 diagrams, class diagram and folder layout: docs/architecture/architecture.md
- Data model (ERD): docs/architecture/er_diagram.md
- Sequence diagrams: docs/architecture/sequence_diagrams.md

Decisions (docs/adr/):
- 0001 modular monolith, 0002 PWA, 0003 ledger instead of real payments, 0004 FastAPI
- 0005 sessions in a cookie, 0006 ledger accounts are labels, 0007 stateless API
- 0008 job queue in Postgres, 0009 Redis only for what we can lose

Specs and planning:
- Ledger, makeup and rollover rules: docs/specs/stakes-and-makeups.md
- Milestones, cut order and risks: docs/roadmap.md

Running it:
- Keys and accounts, step by step: docs/setup.md
- AWS and Terraform: docs/infra.md. When it breaks: docs/runbook.md. Is it ready: docs/readiness.md
- Load tests: docs/perf.md, capacity: docs/capacity.md, game day: docs/postmortems/
- Security: docs/security/threat-model.md
- Helper system and each helper: docs/specs/helpers.md. Photo check: docs/evals.md
- What we found and left out: docs/retro.md

Read only the section you need (stories.md has one heading per area); don't load all of docs/.