# Architecture and data model
 
Starting point from the [PRD](../prd.md). The C4 diagrams, ERD and class diagram get added here on their curriculum days.

## Folder layout

The repo root holds the two apps and the files that start them. Inside the API, every module (`identity`, `ledger`, `quests`, `verification`, and later `helpers`) follows the same pattern as `quests/` below. A module only gets the files it needs, on the day it's built.

```text
questBank/
  docker-compose.yml     # Postgres, Redis, migrations, the API and the worker
  .env.example           # fake config values; copy to .env, which is git-ignored
  apps/
    api/
      questbank/
        main.py          # the API: includes each module's router
        worker.py        # the second program: jobs and the nightly schedule
        wiring.py        # who reacts to which event, and which job calls what
        events.py        # the event bus, inside one transaction
        ai.py            # the only door to Claude: limits, costs, errors
        identity/        # users, sessions, login limiter, profile
        quests/          # quests, occurrences, Today, settlement, makeups, stats
        ledger/          # money, pledges, payouts, unlock, closing
        verification/    # verifiers, photo codes, storage, LeetCode, appeals
        screen_time/     # the other stake: a limit computed from yesterday
        calendars/       # import from a link or a file, with suggestions
        helpers/         # the registry, and gym/, internships/, cooking/, general.py
        social/          # groups, leaderboard, feed
        privacy/         # export and delete, with one rule for every table
        jobs/            # the queue in Postgres, the scheduler, tidying up
      migrations/        # one file per change of the tables
      tests/             # mirrors questbank/: one folder per module
      evals/             # cases for the photo check
      loadtests/
    web/
      src/               # one folder per area: today, pledge, gym, groups, ...
      e2e/               # stories in a real browser
  infra/
    db/                  # extra database for the tests
    game-day/            # two copies of the API behind a load balancer
    terraform/           # AWS
  tools/mcp/             # lets Claude Code ask what is due today
```

Inside a module, the files have the same jobs everywhere: `router.py` (HTTP only), `schemas.py` (JSON
shapes), `service.py` (what happens), `domain.py` or `rules.py` (pure rules), `repository.py` (SQL)
and `models.py` (tables). A module only has the files it needs.

**Rules every module follows**

- `domain.py` never imports FastAPI or SQLAlchemy, so its tests run with no database.
- `repository.py` is the only place that runs SQL for that module.
- `router.py` only translates HTTP to service calls and back.
- One module uses another only through that module's service, never its tables.

## What turned out differently

The rest of this page is the plan from before the code. Where the two disagree, the code and the
[ER diagram](./er_diagram.md) are right.

- **Photos go through the API**, not straight to S3. It has to read them anyway, to remove the GPS
  position and refuse what isn't a picture. At our size that's cheap.
- **Ledger accounts are labels** on an entry, not rows of their own ([ADR 0006](../adr/0006-ledger-accounts-are-labels.md)).
- **The screen-time limit is computed**, not stored. Only "I set it on my phone" is a row.
- **The scheduler is a small loop** with a database lock, not APScheduler: one nightly time and one
  hourly job didn't need a library.
- **Our own exercise catalogue** of 37, not wger's: small, checked, and it never changes under us.
- **Calendars by link or file**, not Google sign-in, and no feed of our own yet.
- **No Sentry and no shadcn/ui.** Structured logs with a request ID, and a few styles of our own, did it.
- **Modules do read each other's tables** in two places, on purpose: `social` and `quests/stats.py`
  need joins that would be slow in Python, and `privacy` must know every table.

## Technical constraints
 
| Layer | Choice |
|---|---|
| Backend | Python 3.13, FastAPI, Pydantic, SQLAlchemy 2.0, Alembic |
| Background work | APScheduler enqueues jobs (nightly settlement per timezone, photo cleanup) into a Postgres job queue with an outbox; a separate worker service runs them, including AI photo checks |
| Cache and rate limits | Redis (shared across API tasks) |
| Database | PostgreSQL (Neon in production) |
| Frontend | React + TypeScript + Vite PWA, TanStack Query, Tailwind + shadcn/ui |
| AI | Claude API (Sonnet for photo checks and recipes, Haiku for classification) |
| Hosting | Stateless API (2 or more tasks, autoscaling) and a worker service on **AWS ECS Fargate behind an ALB**, photos on S3, web on Vercel or Cloudflare Pages |
| Infrastructure as code | Terraform for all AWS resources; state in S3; `terraform plan` runs in CI |
| Testing | pytest, Vitest + React Testing Library, Playwright |
| Load testing | Locust |
| Stretch | pywebpush (reminders) |
| v2 | Native companion apps (Swift with Family Controls, Kotlin) that read `GET /me/screen-time-policy` and enforce limits |
 
## Data model sketch
 
Superseded by the ERD below (Day 4). Kept as the quick index of tables; where the two differed, the ERD wins and this table was updated to match.
 
| Table | Key columns |
|---|---|
| `users` | id, email, password_hash, display_name, avatar_key, timezone, units, week_start, money_stake_enabled, hardcore_mode, practice_week_ends_on, theme_preset, theme_mode, diet_prefs, equipment, created_at |
| `sessions` | id, user_id, expires_at |
| `ledger_accounts` | id, user_id, kind (`external`, `wallet`, `locked`, `at_risk`, `earned_back`, `forfeited`, `rollover_pending`) |
| `ledger_transactions` | id, user_id, kind, idempotency_key (unique), created_at, description |
| `ledger_entries` | id, transaction_id, account_id, amount_cents (signed) |
| `pledges` | id, user_id, money_cents (nullable), screen_time_enabled, rollover_cents, rolled_from_pledge_id, starts_on, ends_on, policy, status (`active`, `closing`, `completed`, `unlocked_early`), unlock_requested_at, unlock_reason, idempotency_key |
| `pledge_quests` | pledge_id, quest_id, weight |
| `quests` | id, user_id, title, task_type, days_of_week, verification_method, target_count, archived_at |
| `quest_occurrences` | id, quest_id, pledge_id, local_date, status (`pending`, `completed`, `missed`, `excused`, `frozen`), share_cents, focus_note, completed_at |
| `makeups` | id, missed_occurrence_id, due_date, merged_into_occurrence_id (nullable), merged_payload (JSON: e.g. extra count, extra muscle groups), status (`pending`, `done`, `failed`, `forgiven`) |
| `screen_time_days` | id, user_id, local_date, completion_pct, limit_minutes (null = unlimited), set_confirmed_at, lifted_at |
| `freeze_days` | id, user_id, local_date, declared_at |
| `appeals` | id, verification_id, created_at |
| `calibrations` | id, quest_id, photo_key, lat, lng, active_from |
| `verification_challenges` | id, occurrence_id, code, instruction, expires_at, used_at |
| `verifications` | id, occurrence_id, challenge_id, method, status, checks (JSON), photo_key, lat, lng, ai_score, created_at |
| `exercises` | id, wger_id, name, muscle_groups, equipment, youtube_id, cues, is_custom, owner_id |
| `workouts` | id, user_id, occurrence_id (nullable), muscle_groups (the split), started_at, ended_at |
| `workout_sets` | id, workout_id, exercise_id, set_number, weight_kg, reps, rpe (1 to 10, optional), created_at |
| `job_sources` | (YAML file, not a table) |
| `applications` | id, user_id, occurrence_id, company, role, url, status, notes, created_at |
| `recipes` | id, title, minutes, ingredients (JSON), steps (JSON), source (`curated` / `ai`) |
| `saved_recipes` | user_id, recipe_id |
| `helper_suggestions` | id, occurrence_id, input_hash, kind, payload (JSON), created_at |
| `google_accounts` | user_id, subject, email, calendar_token (encrypted) |
| `account_tokens` | id, user_id, kind, token_hash, new_email, expires_at |
| `push_devices` | id, user_id, endpoint, p256dh, auth |
| `reminders` | user_id, local_date, kind |
| `timer_runs` | occurrence_id, seen_at, counted_seconds, photo_moments, photos_taken, photo_due_at |
| `workout_templates` | id, user_id, name, muscles, exercise_ids |
| `shopping_items` | id, user_id, item, bought |
| `groups` *(stretch)* | id, name, owner_id, invite_code, created_at |
| `memberships` *(stretch)* | group_id, user_id, share_titles, share_lifts, joined_at |
 
## Entity-relationship diagram (ERD)
 
Every v1 table with its types, keys and constraints. Postgres types: `uuid` keys made by the app, `text` for strings, `int` cents (a single pledge can't approach the 2.1 billion cent limit), `date` for a calendar day in the user's timezone, `timestamptz` for instants, `jsonb` for helper payloads. GitHub renders this diagram automatically.
 
See [ER Diagram](./er_diagram.md)
 
### Decisions where the starter ERD and the sketch disagreed
 
- **Ledger account names:** kept the sketch's names (`wallet`, `rollover_pending`, plus `external`), because `docs/specs/stakes-and-makeups.md` uses them. The starter's `available` became `wallet`. The sketch's `gone` was dropped, because forfeited money always rolls into the next pledge.
- **Stakes:** no separate `stakes` table. A pledge already says which stakes it has (`money_cents` and `screen_time_enabled`), so a second table would store the same fact twice.
- **Screen time:** kept the sketch's `screen_time_days`, one row per user per day, instead of the starter's `screen_time_policies`.
- **Quest schedule:** `days_of_week smallint[]` instead of a JSON `schedule`, because Postgres can check and query an array (`3 = ANY(days_of_week)`) but can't easily constrain free JSON.
- **Quest active flag:** `archived_at` instead of `active`, so you also know when it was archived.
- **Challenges:** split out of `verifications` into `verification_challenges`, because a code is issued before any photo exists and some codes are never used.
 
### Things computed, not stored
 
Streaks, completion %, account balances (the sum of an account's entries), what a pledge has "remaining", and the leaderboard. Storing them would mean keeping two copies of the truth in sync.
 
## Story traces
 
**1. Locking a pledge (PL-2).** David has $100.00 in his wallet and locks $60.00 from Mon Jan 4 to Sun Jan 17 on "Gym" (Mon, Wed, Fri).
- `pledges`: insert 1 row, status `active`, `money_cents` 6000, with the request's `idempotency_key`.
- `pledge_quests`: insert 1 row (pledge, Gym, weight 1).
- `ledger_accounts`: insert this pledge's `locked`, `at_risk`, `earned_back` and `forfeited` accounts.
- `quest_occurrences`: insert 6 rows (Jan 4, 6, 8, 11, 13, 15), each `pending` with `share_cents` 1000 and this `pledge_id`.
- `ledger_transactions`: insert 1 row, kind `lock`. `ledger_entries`: insert 2 rows, wallet -6000 and locked +6000 (they sum to 0).
- All in one database transaction: if any insert fails, nothing is saved.
 
**2. Completing Monday's gym check-in (VE-2).**
- `verification_challenges`: insert 1 row with a code, expiring in 2 minutes. On submit, set its `used_at`.
- `verifications`: insert 1 row, status `accepted`, with each check in `checks` and the photo's S3 key.
- `quest_occurrences`: update Monday's row to `completed`, set `completed_at` and `completed_via = verification`.
- `ledger_transactions`: insert 1 row, kind `release`, with `occurrence_id` and an idempotency key like `release:<occurrence_id>`. `ledger_entries`: locked -1000, earned_back +1000.
- If the same submit arrives twice, the unique idempotency key makes the second one a no-op.
 
**3. Logging 3 sets of bench press inside Monday's chest task (GYM-3).**
- `workouts`: insert 1 row (if none exists for this occurrence) with `muscle_groups` = chest and `occurrence_id` = Monday's gym occurrence.
- `workout_sets`: insert 3 rows, set_number 1, 2 and 3, each with the bench press `exercise_id`, `weight_kg` and `reps`.
- Nothing in the ledger changes: logging sets isn't a check-in.
- Next time David picks chest, "Last" comes from a query on `workout_sets` joined to `workouts`, newest first. It isn't stored separately.
 
**4. A friend viewing the leaderboard (GRP, stretch).**
- Reads only: `memberships` (is the friend in this group?), then for every member with `share_titles` true, their `quest_occurrences` for the week, counting `completed` against the total.
- Nothing is inserted. The leaderboard is computed (and cached in Redis for 60 seconds from Jan 24), so it can't go out of date.
- A member with `share_titles` false shows only a percentage, never quest titles. That's a privacy rule the query enforces.

## Context Diagram
QuestBank is one system, drawn as a single box. Its only users are people: a user on a phone or laptop, and friends who see that user through groups. QuestBank depends on four outside services in v1. The Claude API checks photos and writes recipes and AI plans. LeetCode confirms accepted submissions. wger supplies the exercise catalogue, and Google Calendar syncs events. Any calendar app can subscribe to a user's ICS feed. Errors are reported to Sentry. Two links are planned for later and drawn dashed: an email sender for password resets, and browser push services for reminders. YouTube form videos play in an embedded player in the user's browser, so QuestBank never calls YouTube. There is no payment provider in v1. Money is tracked in QuestBank's own ledger.

```mermaid
flowchart LR
    you([Person: user, on phone or laptop]) --> qb[QuestBank]
    friend([Person: friend in your group]) --> qb
    qb --> claude[Claude API: photo checks, recipes, AI plans]
    qb --> lc[LeetCode: accepted submissions]
    qb --> wger[wger: exercise catalogue]
    qb --> gcal[Google Calendar: events]
    qb --> ics[Any calendar's ICS feed]
    qb -.->|later| email[Email sender: password reset]
    qb -.->|later| push[Browser push services: reminders]
    qb --> sentry[Sentry: error reports]
    you -.->|embedded player| yt[YouTube: form videos]
```

## Container Diagram
QuestBank runs as three containers and three data stores. The React PWA is static files served from Vercel or Cloudflare Pages. It calls the FastAPI app over HTTPS with JSON, and it uploads photos straight to S3 using a presigned URL, so large files never pass through the API. The FastAPI app runs as two or more identical copies and handles every user request. The worker service runs background jobs, and a scheduler inside it adds the nightly settle and cleanup jobs to a queue. That queue is a table in PostgreSQL, not a separate product. PostgreSQL holds all lasting data, Redis holds the cache and the shared rate limits, and S3 holds photos. Both the API and the worker read and write all three stores. The API calls the Claude API and LeetCode during requests. The worker calls the Claude API, Google Calendar and wger, and will call browser push services later. Both send errors to Sentry. Every arrow starts at something that runs code; the data stores never call anything. Where the containers run (load balancer, ECS) is shown in the deployment diagram.

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TB
    subgraph people [People and devices]
        direction LR
        you([User])
        cal([Calendar app])
    end
    subgraph qb [QuestBank]
        direction LR
        worker[Worker service<br/>+ scheduler]
        pwa[React PWA<br/>static files]
        api[FastAPI app<br/>2+ copies]
    end
    subgraph below [" "]
    direction LR
    subgraph stores [Data stores]
        direction LR
        s3[(S3<br/>photos)]
        db[(PostgreSQL<br/>data + job queue)]
        redis[(Redis<br/>cache, rate limits)]
    end
    subgraph ext [Outside services]
        direction LR
        lc[LeetCode<br/>accepted submissions]
        email[Email sender<br/>password reset, later]
        claude[Claude API<br/>photo checks, AI plans]
        sentry[Sentry<br/>error reports]
        gcal[Google Calendar<br/>event sync]
        wger[wger<br/>exercise catalogue]
        push[Browser push<br/>reminders, later]
    end
    end
    you -->|HTTPS| pwa
    cal -->|ICS feed| api
    pwa -->|JSON API| api
    pwa -->|photo upload| s3
    api --> stores
    worker --> stores
    api --> lc
    api -.-> email
    api --> claude
    api --> sentry
    worker --> claude
    worker --> sentry
    worker --> gcal
    worker --> wger
    worker -.-> push
    linkStyle 4,6,7,8,9 stroke:#2f80ed,stroke-width:2px
    linkStyle 5,10,11,12,13,14 stroke:#e8833a,stroke-width:2px
    style below fill:none,stroke:none
```

## Class Diagram
The class diagram shows the domain classes grouped by module: Quests, Verification, Helpers and Ledger. Interfaces (marked <<interface>>) are the points where new behaviour plugs in without changing old code. A new proof type is a new Verifier, a new helper is a new TaskHelper registered in the HelperRegistry, and a new way to share out money is a new PayoutPolicy. Money is a small immutable value in whole cents that the rest of the ledger is built on. Each LedgerTransaction owns two or more Entries that must sum to zero. The Ledger builds transactions but never edits saved ones. The arrows between modules show what each one needs from Quests: verifiers check a QuestOccurrence, the HelperRegistry reads a Quest's task type, and the Ledger settles occurrences.

```mermaid
    classDiagram
    direction TB
    namespace Quests {
        class Quest {
            +title str
            +task_type str
            +days_of_week set~int~
            +is_due_on(day) bool
        }
        class QuestOccurrence {
            +quest_id UUID
            +local_date date
            +status str
            +share Money
            +can_check_in(today) bool
            +complete(at, via)
            +mark_missed()
            +freeze()
            +is_settled() bool
        }
    }
    namespace Verification {
        class Verifier {
            <<interface>>
            +verify(occurrence, evidence) VerificationResult
        }
        class PhotoVerifier
        class LeetCodeVerifier
        class TimerVerifier
        class VerifierFactory {
            +for_type(verification_type) Verifier
        }
    }
    namespace Helpers {
        class TaskHelper {
            <<interface>>
            +matches(title) bool
            +suggest(occurrence, input) HelperView
        }
        class GymHelper
        class InternshipHelper
        class CookingHelper
        class GeneralAIHelper
        class HelperRegistry {
            +register(helper)
            +for_task(quest) TaskHelper
        }
    }
    namespace LedgerModule {
        class Money {
            +cents int
            +__add__(other) Money
            +__sub__(other) Money
            +split(n) list~Money~
            +split_weighted(weights) list~Money~
            +__str__() str
        }
        class Entry {
            +account str
            +amount Money
            +direction str
        }
        class LedgerTransaction {
            +kind str
            +idempotency_key str
            +entries list~Entry~
            +is_balanced() bool
        }
        class Ledger {
            +lock(pledge) LedgerTransaction
            +release(occurrence) LedgerTransaction
            +hold(occurrence) LedgerTransaction
            +refund(makeup) LedgerTransaction
            +forfeit(makeup) LedgerTransaction
            +balance(entries, account) Money
        }
        class PayoutPolicy {
            <<interface>>
            +shares(pledge, occurrences) list~Money~
        }
        class EqualSplit
        class WeightedSplit
    }

    Quest "1" --> "*" QuestOccurrence : happens as
    QuestOccurrence --> Money : share

    Verifier <|.. PhotoVerifier
    Verifier <|.. LeetCodeVerifier
    Verifier <|.. TimerVerifier
    VerifierFactory ..> Verifier : creates
    Verifier ..> QuestOccurrence : checks

    TaskHelper <|.. GymHelper
    TaskHelper <|.. InternshipHelper
    TaskHelper <|.. CookingHelper
    TaskHelper <|.. GeneralAIHelper
    HelperRegistry o-- TaskHelper : falls back to GeneralAIHelper
    HelperRegistry ..> Quest : reads task_type

    LedgerTransaction *-- "2..*" Entry
    Entry --> Money
    Ledger ..> LedgerTransaction : builds
    Ledger ..> QuestOccurrence : settles
    PayoutPolicy <|.. EqualSplit
    PayoutPolicy <|.. WeightedSplit
    PayoutPolicy ..> Money : returns shares
```

## Sequence Diagrams
Please see [this file](./sequence_diagrams.md)