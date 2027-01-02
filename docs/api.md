# QuestBank API (v1 design)
 
The contract between the React app and the FastAPI server. Every Must story in [stories.md](stories.md) maps to at least one endpoint below. FastAPI will publish the live version at `/docs` (OpenAPI); this file is the design it must match.
 
## Conventions
 
- **Base URL:** `/` in development (`http://localhost:8000`), `https://api.<your-domain>` in production. No version prefix in v1; if a breaking change is ever needed, add `/v2` for the changed routes.
- **Format:** JSON in and out (`Content-Type: application/json`), except photo uploads, which use `multipart/form-data`.
- **Names:** paths are plural nouns in kebab-case (`/screen-time-policy`); JSON fields are `snake_case`.
- **Auth:** login sets an `HttpOnly`, `Secure`, `SameSite=Lax` session cookie. Every route except `/auth/singup`, `/auth/login` and `/health` requires it. No cookie or an expired one gives `401`.
- **Ownership:** asking for another user's resource returns `404`, not `403`, so the API never confirms that someone else's ID exists. `403` is used only when you can see a thing but aren't allowed to do the action (for example a non-owner editing a group).
- **Money:** always integer cents (`amount_cents: 6000`), never floats. The client formats it.
- **Dates and times:** a calendar day is `YYYY-MM-DD` in the user's timezone (`local_date`). An instant is ISO 8601 in UTC (`2026-12-21T17:05:00Z`).
- **IDs:** UUIDs.
- **Idempotency:** `POST` routes that move money or complete things (`/wallet/deposits`, `/pledges`, `/verifications`, `/occurrences/{id}/honor`) take an `Idempotency-Key` header (a UUID the client makes per tap). The same key twice returns the first result instead of doing the work again.
- **Lists:** return `{"items": [...], "next_cursor": "..." | null}` and accept `?limit=` (default 20, max 100) and `?cursor=`.
- **Errors:** every error uses one shape, below.
 
## Error format
 
```json
{
  "error": {
    "code": "quest_days_required",
    "message": "Pick at least one day",
    "fields": {"days_of_week": "Pick at least one day"}
  }
}
```
 
- `code` is stable and machine-readable (the frontend switches on it); `message` is safe to show a user; `fields` appears only on `422`.
- Status codes used: `200` OK, `201` created, `202` accepted (work continues in the background), `204` no content, `400` malformed request, `401` not logged in, `403` not allowed, `404` not found (or not yours), `409` conflicts with current state, `410` gone (expired), `422` validation failed, `429` too many requests.
 
## Endpoints
 
### Health
 
| Method | Path | Who | Request | Success | Errors | Story |
| --- | --- | --- | --- | --- | --- | --- |
| GET | /health | anyone | none | 200 `{"status":"ok"}` | none | (ops) |
 
### Auth and profile
 
| Method | Path | Who | Request | Success | Errors | Story |
| --- | --- | --- | --- | --- | --- | --- |
| POST | /auth/signup | anyone | email, password, display_name, timezone | 201 user, sets session cookie | 409 `email_taken`, 422 | AUTH-1 |
| POST | /auth/login | anyone | email, password | 200 user, sets session cookie (30-day sliding expiry) | 401 `bad_credentials`, 429 | AUTH-2, AUTH-4 |
| POST | /auth/logout | logged in | none | 204, clears cookie and deletes the session row | 401 | AUTH-3 |
| GET | /me | logged in | none | 200 user with settings | 401 | PRO-1, AUTH-8 |
| PATCH | /me | logged in | any of display_name, timezone, units, week_start, equipment, diet_prefs, money_stake_enabled | 200 user | 409 `active_pledge` (turning money off during a pledge), 422 | PRO-2, PRO-6, PL-8 |
| POST | /auth/password-reset | anyone | email | 202, the same answer for an unknown address | 422, 429 | AUTH-5 |
| POST | /auth/password-reset/confirm | has the link | token, password | 204, and every device is logged out | 410 `link_expired`, 422 | AUTH-5 |
| POST | /me/password | logged in | current_password, new_password | 204, and your other devices are logged out | 403 `wrong_password`, 422, 429 | PRO-4 |
| POST | /me/email | logged in | new email, password | 202, a link goes to the new address | 403 `wrong_password`, 422, 429 | PRO-4 |
| POST | /auth/email/confirm | has the link | token | 204, the address changes now | 410 `link_expired` | PRO-4 |
| GET | /auth/options | anyone | none | 200 which ways to log in exist here | none | AUTH-7 |
| GET | /auth/google/start | anyone | `?next=` | 307 to Google | 404 when it is off | AUTH-7 |
| GET | /auth/google/callback | Google sends you here | code, state | 303 back to the app, logged in | 303 to the login page with a reason | AUTH-7, CAL-1 |
| GET | /me/connections | logged in | none | 200 what you have connected | 401 | CAL-1 |
| GET | /me/google-calendar/start | logged in | none | 307 to Google, which asks for the calendar | 401 | CAL-1 |
| POST | /me/google-calendar/suggestions | logged in | none | 200 the same as /calendar/suggestions | 401, 409 `google_reconnect`, 503 `google_unavailable` | CAL-1 |
| DELETE | /me/google-calendar | logged in | none | 204, and Google forgets it too | 401 | CAL-1 |
| PUT | /me/avatar | logged in | multipart image (max 5 MB) | 200 user | 401, 422, 429 | PRO-1 |
| GET | /me/avatar | logged in | none | 307 to a link that lives 5 minutes | 401, 404 | PRO-1 |
| DELETE | /me/avatar | logged in | none | 200 user | 401 | PRO-1 |
| GET | /me/overview | logged in | none | 200 all your numbers on one page | 401 | PRO-1 |
| GET | /me/reminders | logged in | none | 200 the public key, and if reminders are on | 401 | NOTIF-1 |
| POST | /me/reminders/devices | logged in | what the browser gave you | 204 | 401, 422 | NOTIF-1 |
| POST | /me/reminders/devices/remove | logged in | endpoint | 204 | 401 | NOTIF-1 |
| POST | /me/reminders/test | logged in | none | 202, one reminder now | 401, 429 | NOTIF-1 |
| GET | /me/stats | logged in | none | 200 completion % (today, week, overall), current and best streak | 401 | PRO-1, QU-6 |
 
AUTH-8 (send me to login and back) is a frontend rule: any `401` sends the app to `/login?next=<path>`.
 
### Quests and Today
 
| Method | Path | Who | Request | Success | Errors | Story |
| --- | --- | --- | --- | --- | --- | --- |
| GET | /quests | logged in | `?include_archived=false` | 200 list of your quests | 401 | QU-1 |
| POST | /quests | logged in | title, days_of_week, verification_method, task_type (optional: guessed from title if left out), target_count (optional) | 201 quest (with the guessed task_type) | 422 `quest_days_required` | QU-1, QU-2 |
| GET | /quests/{id} | owner | none | 200 quest with streak and completion % | 404 | QU-6 |
| PATCH | /quests/{id} | owner | any of title, days_of_week, task_type, verification_method, target_count | 200 quest | 404, 409 `quest_in_locked_pledge` (schedule change), 422 | QU-2, QU-5 |
| POST | /quests/{id}/archive | owner | none | 200 quest with archived_at | 404, 409 `quest_in_locked_pledge` | QU-5 |
| PUT | /quests/order | logged in | quest_ids, in your order | 204 | 401, 422 | THEME-5 |
| POST | /calendar/suggestions | logged in | multipart: link or file | 200 titles with their days, is_habit, added. Creates nothing | 401, 422 `bad_calendar`, 429 | CAL-2, CAL-3 |
| GET | /today | logged in | none | 200 today's occurrences (with quest, status, share_cents, makeups merged in), progress %, screen-time banner | 401 | QU-3, SCR-2 |
| GET | /occurrences/{id} | owner | none | 200 occurrence with quest and focus_note | 404 | QU-4 |
| PATCH | /occurrences/{id} | owner | focus_note | 200 occurrence | 404, 409 `occurrence_settled`, 422 | QU-8 |
| GET | /occurrences/{id}/helper | owner | none | 200 the helper's view. `kind` says which one: `gym`, `internships`, `cooking` or `general` | 404 | HE-1, HE-2, GYM-1, GYM-4 |
 
Archiving is a `POST` to a sub-resource, not a `DELETE`, because the quest isn't deleted: its history stays.
 
### Wallet, pledges and the ledger
 
| Method | Path | Who | Request | Success | Errors | Story |
| --- | --- | --- | --- | --- | --- | --- |
| POST | /wallet/deposits | logged in | amount_cents + Idempotency-Key | 201 transaction, new wallet balance | 403 `money_stake_off`, 422 `amount_invalid` | PL-1 |
| POST | /pledges/preview | logged in | money_cents, screen_time_enabled, starts_on, ends_on, quest_ids | 200 list of occurrences with share_cents (sums exactly to money_cents) | 422 `no_occurrences_in_period` | PL-3 |
| POST | /pledges | logged in | money_cents (nullable), screen_time_enabled, starts_on, ends_on, quest_ids + Idempotency-Key | 201 pledge, status `active` | 403 `money_stake_off`, 409 `active_pledge_exists`, 409 `insufficient_wallet`, 409 `practice_week`, 422 | PL-2, SCR-1 |
| GET | /pledges | logged in | none | 200 your pledges, newest first | 401 | PL-4 |
| GET | /pledges/{id} | owner | none | 200 pledge with progress: locked, at_risk, earned_back, forfeited, remaining, % of period | 404 | PL-4 |
| PATCH | /pledges/{id} | owner | anything | never succeeds once locked | 409 `pledge_locked` | PL-2 |
| GET | /pledges/{id}/result | owner | none | 200 percent, best streak, makeups done, and the quests to start again with | 404 | PL-7 |
| POST | /pledges/{id}/unlock-requests | owner | reason, confirmation_sentence | 202 unlock request with cooldown_ends_at | 404, 409 `unlock_already_requested`, 422 `sentence_mismatch` | ST-7 |
| DELETE | /pledges/{id}/unlock-requests/current | owner | none | 204, cancelled during cooldown | 404 | ST-7 |
| POST | /pledges/{id}/unlock-requests/current/confirm | owner | none | 200 pledge `unlocked_early`, fee and refund amounts | 404, 409 `cooldown_not_over` | ST-7 |
| GET | /me/freeze-days | logged in | none | 200 upcoming days, left_this_month | 401 | FAIR-1 |
| POST | /me/freeze-days | logged in | day | 201 the same | 409 `too_late_to_freeze`, 409 `no_freezes_left`, 409 `last_pledge_day` | FAIR-1 |
| POST | /me/practice-week/end | logged in | none | 200 user | 401 | FAIR-2 |
| GET | /ledger/summary | logged in | none | 200 balance per account (cents) | 401 | PL-4, PL-5 |
| GET | /ledger/transactions | logged in | `?limit=&cursor=` | 200 page of transactions with their entries, newest first | 401 | PL-5 |
 
There is deliberately no `PATCH` or `DELETE` on ledger transactions: the ledger is append-only.
 
### Settlement, makeups and screen time
 
| Method | Path | Who | Request | Success | Errors | Story |
| --- | --- | --- | --- | --- | --- | --- |
| (job) | nightly settlement | the scheduler, not a route | per user, after local midnight | marks misses, creates makeups, moves money, closes pledges, handles rollover | n/a | ST-1, ST-2, ST-4, ST-5, ST-6 |
| GET | /makeups | logged in | `?status=pending` | 200 makeups with their merged plan and due_date | 401 | ST-2 |
| GET | /me/screen-time-policy | logged in | none | 200 local_date, limit_minutes (null = unlimited), reason, categories, lifts_when, lifted_at | 401 | SCR-2, SCR-4, SCR-6 |
| POST | /me/screen-time-policy/confirmations | logged in | none ("I set it") | 204 | 401 | SCR-3 |
| GET | /me/screen-time-days | logged in | none | 200 day and limit_minutes for 30 days | 401 | SCR-7 |
 
Settlement has no public route: nothing a user sends should be able to trigger it. Completing a makeup happens through the normal check-in routes (ST-3), and the limit lifts as a side effect of completion (SCR-4).
 
### Verification
 
| Method | Path | Who | Request | Success | Errors | Story |
| --- | --- | --- | --- | --- | --- | --- |
| POST | /quests/{id}/calibrations | owner | multipart: reference photo, latitude, longitude | 201 calibration | 404, 422 `location_required` | VE-1 |
| POST | /verifications/challenges | owner of occurrence | occurrence_id | 201 code, instruction, expires_at (2 min) | 404, 409 `already_completed`, 409 `not_calibrated`, 409 `not_today` | VE-2 |
| POST | /verifications | owner | multipart: challenge code, photo, latitude, longitude + Idempotency-Key | 202 verification: status `checking` / `accepted` / `rejected`, with reasons | 404, 409 `already_completed`, 410 `code_expired`, 422 | VE-2, VE-6 |
| GET | /verifications/{id} | owner | none | 200 verification with status and reasons | 404 | VE-6 |
| POST | /verifications/{id}/appeal | owner | none | 200 left_this_month | 404, 409 `cannot_appeal`, 409 `no_appeals_left` | FAIR-3 |
| POST | /occurrences/{id}/leetcode | owner | none | 200 occurrence `completed` | 404, 409 `no_leetcode_username`, 422 `verification_rejected` ("0 of 1 done today"), 503 `leetcode_unavailable` | VE-3 |
| POST | /occurrences/{id}/honor | owner | sentence (min 10 chars) + Idempotency-Key | 200 occurrence `completed`, badge `honor` | 404, 409 `already_completed`, 409 `not_today`, 422 | VE-5 |
| POST | /occurrences/{id}/timer | owner | none, every 15 seconds | 200 seconds counted, and if a photo is due. Starts it the first time | 404, 409 `not_today` | VE-4 |
| POST | /occurrences/{id}/timer/photo | owner | multipart: photo | 200 the timer | 404, 409 `no_photo_asked`, 409 `photo_missed`, 422 | VE-4 |
 
The photo is checked by the worker, so the answer may be `checking`, or `pending_review` while Claude is down. Ask `GET /verifications/{id}` again until it's `accepted` or `rejected`.

Rejections are `202` with `status: "rejected"`, not `4xx`: the request was valid and the server did its job; the check-in just failed. Each failed check names itself (`code`, `location`, `photo_match`, `time_window`) so the UI can explain it (VE-6). Photos are deleted after 30 days by a scheduled job (NOTIF-3), so `photo_url` can be `null` on older verifications.
 
### Helpers
 
| Method | Path | Who | Request | Success | Errors | Story |
| --- | --- | --- | --- | --- | --- | --- |
| GET | /exercises | logged in | `?muscle=&q=` | 200 the catalogue plus your own, with form cues | 401 | GYM-1, GYM-2, GYM-5 |
| POST | /exercises | logged in | name, muscle, equipment, youtube_id (optional) | 201 your own exercise | 409 `exercise_exists`, 422 | GYM-5 |
| PUT | /occurrences/{id}/workout | owner | muscles, exercise_ids (picks and swaps) or `fresh: true` | 200 the gym view | 404, 409 `occurrence_settled`, 422 | GYM-1, GYM-5 |
| POST | /occurrences/{id}/sets | owner | exercise_id, weight (in your unit), reps | 201 set, with `new_record` | 404, 409 `occurrence_settled`, 422 | GYM-3, GYM-7 |
| PATCH | /sets/{id} | owner | weight, reps | 200 set | 404, 409 `occurrence_settled`, 422 | GYM-3 |
| DELETE | /sets/{id} | owner | none | 204 | 404, 409 `occurrence_settled` | GYM-3 |
| GET | /exercises/{id}/history | logged in | none | 200 each day you did it, with an estimated one-rep max | 404 | GYM-4, GYM-7 |
| GET | /me/records | logged in | none | 200 your best set of each exercise | 401 | GYM-7 |
| GET | /me/workouts | logged in | none | 200 your last 100 workouts | 401 | GYM-10 |
| POST | /me/workout-templates | logged in | name, muscles, exercise_ids | 201 template | 401, 422 | GYM-8 |
| DELETE | /me/workout-templates/{id} | owner | none | 204 | 404 | GYM-8 |
| POST | /me/coach | logged in | question | 200 an answer from your own lifts | 422, 429 `ai_limit`, 503 `ai_unavailable` | none |
| POST | /occurrences/{id}/applications | owner | company, role, url | 201 the internships view (completes the task at the target) | 404, 409 `duplicate_application`, 409 `not_today`, 422 | JOB-2, JOB-3 |
| GET | /me/applications | logged in | none | 200 all your applications | 401 | JOB-4 |
| PATCH | /applications/{id} | owner | status | 200 application | 404, 422 | JOB-4 |
| DELETE | /applications/{id} | owner | none | 204 (takes nothing back after completion) | 404 | JOB-2 |
| POST | /occurrences/{id}/recipes | owner | craving, minutes, fridge, again | 200 the cooking view. `sorry: true` when Claude couldn't help | 404, 409 `no_more_ideas`, 429 `ai_limit` | COOK-1, HE-3 |
| POST | /me/recipes | logged in | a recipe | 201 your saved recipes | 401, 422 | COOK-4 |
| GET | /me/recipes | logged in | none | 200 your saved recipes | 401 | COOK-4 |
| GET, POST | /me/shopping-list | logged in | items, for POST | 200 the list | 401, 422 | COOK-5 |
| PATCH | /me/shopping-list/{id} | owner | bought | 200 the item | 404 | COOK-5 |
| DELETE | /me/shopping-list/bought | logged in | none | 204 | 401 | COOK-5 |
| DELETE | /me/recipes/{id} | owner | none | 204 | 404 | COOK-4 |
| POST | /occurrences/{id}/plan | owner | none | 200 the general view with a new plan | 404, 409 `no_more_ideas`, 422 `no_plan`, 429 `ai_limit`, 503 `ai_unavailable` | AI-1, AI-3, HE-3 |
| PATCH | /occurrences/{id}/plan/steps/{number} | owner | done | 200 the general view | 404 | AI-2 |
 
### Your data

| Method | Path | Who | Request | Success | Errors | Story |
| --- | --- | --- | --- | --- | --- | --- |
| GET | /me/export | logged in | none | 200 a JSON file: every row about you, by table | 401 | PRO-5 |
| POST | /me/delete | logged in | password | 204, and logged out | 401, 403 `wrong_password`, 409 `active_pledge`, 429 | PRO-5 |

### Groups

Strangers always get `404`. A member gets `403` for what only the owner may do. No answer contains money.

| Method | Path | Who | Request | Success | Errors | Story |
| --- | --- | --- | --- | --- | --- | --- |
| GET | /groups | logged in | none | 200 your groups | 401 | GRP-1 |
| POST | /groups | logged in | name | 201 group with its invite code | 401, 422 | GRP-1 |
| POST | /groups/join | logged in | code | 200 group. Twice changes nothing | 404 `invite_expired`, 409 `group_full`, 429 | GRP-2 |
| GET | /groups/{id} | member | none | 200 members, and what you share | 404 | GRP-1 |
| DELETE | /groups/{id} | owner | none | 204 | 403 `not_the_owner`, 404 | GRP-6 |
| PUT | /groups/{id}/me | member | share_completion, share_titles, share_lifts | 200 group | 404, 422 | GRP-5 |
| DELETE | /groups/{id}/members/{user_id} | yourself, or the owner | none | 204 | 403 `not_the_owner`, 404 | GRP-6 |
| POST | /groups/{id}/invite | owner | none | 200 group with a new code | 403 `not_the_owner`, 404 | GRP-1 |
| GET | /groups/{id}/leaderboard | member | none | 200 this week's places, at most a minute old | 404 | GRP-3 |
| GET | /groups/{id}/lifts | member | none | 200 best lifts of those who share them | 404 | GRP-4 |
| GET | /groups/{id}/feed | member | none | 200 the last 30 lines | 404 | GRP-3 |

 
## Full examples
 
### Lock a pledge: `POST /pledges`
 
```http
POST /pledges
Content-Type: application/json
Cookie: session=...
Idempotency-Key: 3b1f6a52-0c8e-4d0b-9a57-1c2d3e4f5a6b
 
{"money_cents": 6000, "screen_time_enabled": false, "starts_on": "2027-01-04", "ends_on": "2027-01-17", "quest_ids": ["7f3c2a10-..."]}
```
 
```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /pledges/c9d8e7f6-...
 
{
  "id": "c9d8e7f6-...",
  "status": "active",
  "money_cents": 6000,
  "screen_time_enabled": false,
  "starts_on": "2027-01-04",
  "ends_on": "2027-01-17",
  "occurrence_count": 6,
  "share_cents": [1000, 1000, 1000, 1000, 1000, 1000],
  "balances": {"wallet": 4000, "locked": 6000}
}
```
 
Errors: `409 {"error": {"code": "active_pledge_exists", "message": "You already have an active pledge."}}`, `409 insufficient_wallet` ("You only have $40.00 available"), `422 no_occurrences_in_period`. Sending the same `Idempotency-Key` again returns this same `201` body without creating a second pledge.
 
### Load Today: `GET /today`
 
```http
GET /today
Cookie: session=...
```
 
```http
HTTP/1.1 200 OK
Content-Type: application/json
 
{
  "local_date": "2027-01-04",
  "progress": {"done": 1, "total": 3, "percent": 33},
  "screen_time": {"limit_minutes": 60, "reason": "Yesterday was 60% done", "lifted_at": null},
  "occurrences": [
    {
      "id": "a1b2c3d4-...",
      "quest": {"id": "7f3c2a10-...", "title": "Gym", "task_type": "gym", "verification_method": "photo"},
      "status": "pending",
      "share_cents": 1000,
      "focus_note": "Chest + Back",
      "makeup": {"id": "m9...", "from_local_date": "2027-01-03", "merged_payload": {"extra_muscle_groups": ["arms"]}}
    },
    {
      "id": "e5f6a7b8-...",
      "quest": {"id": "8a9b...", "title": "Apply to internships", "task_type": "internships", "verification_method": "application_log"},
      "status": "completed",
      "share_cents": 500,
      "focus_note": null,
      "makeup": null
    }
  ]
}
```
 
Errors: `401 not_authenticated`. With the money stake off, `share_cents` is left out of every occurrence (PL-8).
 
### Check in with a photo: `POST /verifications`
 
Step 1 gets a code; step 2 submits the photo.
 
```http
POST /verifications/challenges
Content-Type: application/json
Cookie: session=...
 
{"occurrence_id": "a1b2c3d4-..."}
```
 
```http
HTTP/1.1 201 Created
 
{"code": "K7Q2", "instruction": "Hold up 3 fingers next to the code", "expires_at": "2027-01-04T17:07:00Z"}
```
 
```http
POST /verifications
Content-Type: multipart/form-data; boundary=---x
Cookie: session=...
Idempotency-Key: 0e9d8c7b-...
 
code=K7Q2, latitude=37.7749, longitude=-122.4194, photo=<binary JPEG>
```
 
```http
HTTP/1.1 200 OK
 
{
  "id": "v1...",
  "status": "rejected",
  "checks": [
    {"name": "code", "passed": true},
    {"name": "location", "passed": false, "reason": "You're not at your calibrated spot (2.0 km away)."},
    {"name": "photo_match", "passed": true}
  ],
  "occurrence": {"id": "a1b2c3d4-...", "status": "pending"}
}
```
 
On success `status` is `accepted`, every check passes, the occurrence becomes `completed`, and its share moves `locked → earned_back` (or `at_risk → earned_back` for a makeup). Errors: `410 code_expired` ("Code expired. Get a new one."), `409 already_completed` ("Already checked in."), `422` for a missing photo or coordinates.
