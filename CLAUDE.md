# QuestBank

## What this is
A habit app: users lock a pledge and earn it back by completing verified daily quests.
Also a fitness tracker and friend groups. This is a learning project: I write the feature code myself.

## How Claude should help me
- Explain and review. Don't write feature code unless I explicitly ask.
- When I'm stuck, give a hint first. Give the answer only if I ask again.
- Point out missing tests and security problems.

## Stack
- apps/api: Python 3.13, FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL, pytest
- apps/web: React, TypeScript, Vite, TanStack Query, Tailwind, Vitest
- Docker Compose for local development

## Commands


## Conventions
- Money is integer cents, never floats.
- Times are converted to the user's time zone only for display and day boundaries.
- Branches: feat/<ticket number>-<short-name>. Commits: Conventional Commits.
- Every endpoint has tests for success, 401 (not logged in) and 403 (not yours).

## Where things are
- Requirements: docs/prd.md
- API design: docs/api.md
- Architecture and data model: docs/architecture.md
- Decisions: docs/adr/