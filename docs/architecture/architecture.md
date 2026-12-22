# Architecture and data model
 
Starting point from the [PRD](prd.md). The C4 diagrams, ERD and class diagram get added here on their curriculum days.
 
## Technical constraints
 
| Layer | Choice |
|---|---|
| Backend | Python 3.13, FastAPI, Pydantic, SQLAlchemy 2.0, Alembic |
| Background work | APScheduler enqueues jobs (nightly settlement per timezone, photo cleanup, rollover expiry) into a Postgres job queue with an outbox; a separate worker service runs them, including AI photo checks |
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
| `users` | id, email, password_hash, display_name, avatar_url, timezone, units, week_start, money_stake_enabled, hardcore_mode, practice_week_ends_on, theme_preset, theme_mode, diet_prefs, equipment, created_at |
| `sessions` | id, user_id, expires_at |
| `ledger_accounts` | id, user_id, kind (`external`, `wallet`, `locked`, `at_risk`, `earned_back`, `forfeited`, `rollover_pending`, `gone`) |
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
| `calendar_connections` | id, user_id, provider, encrypted_token, ics_url |
| `groups` *(stretch)* | id, name, owner_id, invite_code, created_at |
| `memberships` *(stretch)* | group_id, user_id, share_titles, share_lifts, joined_at |
 
## Entity-relationship diagram (ERD)
 
Every v1 table with its types, keys and constraints. Postgres types: `uuid` keys made by the app, `text` for strings, `int` cents (a single pledge can't approach the 2.1 billion cent limit), `date` for a calendar day in the user's timezone, `timestamptz` for instants, `jsonb` for helper payloads. GitHub renders this diagram automatically.
 
See [ER Diagram](./er_diagram.md)
 
### Decisions where the starter ERD and the sketch disagreed
 
- **Ledger account names:** kept the sketch's names (`wallet`, `rollover_pending`, `gone`, plus `external`), because `docs/specs/stakes-and-makeups.md` uses them. The starter's `available` became `wallet`.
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