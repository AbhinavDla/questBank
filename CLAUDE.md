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
 
## Conventions
- Money is integer cents, never floats.
- Times are stored in UTC; convert to the user's time zone only for display and day boundaries.
- Branches: feat/<ticket number>-<short-name>. Commits: Conventional Commits.
- Every endpoint has tests for success, 401 (not logged in) and 403 (not yours).
- Ledger rows are never edited or deleted. Every money change is a balanced transaction
  with an idempotency key.
 
## Domain words
- Pledge: money locked for a period, earned back by completing tasks.
- Stake: what's at risk if you miss: money, screen time, or both.
- Occurrence: one task on one local day.
- Makeup: yesterday's missed task, carried over one day only, merged into today by its task type.
- at_risk: a missed share held for one day; refunded if the makeup is done, forfeited if not.
- Rollover: unearned money that gets one more chance in the next pledge.
- Freeze day: a day declared in advance that counts as neither done nor missed.
- Helper: the built-in assistant for a task type (gym, internships, cooking, AI fallback).
 
## Where things are
Requirements (Day 2):
- Product overview, goals, scope and feature map: docs/prd.md
- Personas and their end-to-end scenarios: docs/personas.md
- User stories with acceptance criteria, all areas: docs/stories.md. Story IDs like PL-3 are stable.
 
Written later, on their own days:
- API design: docs/api.md
- Architecture and data model: docs/architecture.md
- Decisions: docs/adr/
- Ledger, makeup and rollover rules: docs/specs/stakes-and-makeups.md
- Security: docs/security/threat-model.md
- Helper system and each helper: docs/specs/helpers.md
- Milestones, cut order and risks: docs/roadmap.md
 
Read only the section you need (stories.md has one heading per area); don't load all of docs/.