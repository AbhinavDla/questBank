# Day 6 tickets

86 issues: every Must story split into 1 to 3 tickets (about 90 minutes each), plus 3 setup tickets from Days 7 and 8. `setup-day6.sh` creates all of them.


## M0: First slice (due 2027-01-02, 25 tickets)

- Ledger domain: entries, transactions and balances `feat api size:M`
- CI: lint, types and tests on every PR; protect main `chore api size:S`
- Money value object, test-first `chore api size:S`
- [AUTH-1] API: sign up with Argon2id hashing `feat api size:M`
- [AUTH-1] Web: sign-up form with validation `feat web size:S`
- [AUTH-2] API: log in and set the session cookie `feat api size:M`
- [AUTH-2] API: login rate limit (5 failures per email per 15 min) `feat api size:S`
- [AUTH-2] Web: login page `feat web size:S`
- [AUTH-3] Log out on server and client `feat api web size:S`
- [AUTH-4] API: 30-day sliding sessions `feat api size:S`
- [AUTH-8] Web: protected routes with ?next= redirect `feat web size:S`
- [AUTH-8] API: return 404 for other users' resources `feat api size:S`
- [QU-1] API: create a quest and generate occurrences `feat api size:M`
- [QU-1] Web: new quest form `feat web size:S`
- [QU-2] API: detect task type from the title `feat api size:S`
- [QU-2] Web: task type chip with override `feat web size:S`
- [QU-3] API: GET /today `feat api size:M`
- [QU-3] Web: Today view `feat web size:M`
- [QU-4] Web: occurrence page with helper slot and Check in `feat web size:S`
- [QU-5] API: edit and archive quests (pledge lock rules) `feat api size:M`
- [QU-5] Web: edit and archive a quest `feat web size:S`
- [VE-5] Honor check-in (API and UI) `feat api web size:S`
- [PRO-1] API: profile and stats `feat api size:S`
- [PRO-1] Web: profile page and avatar upload `feat web size:S`
- [PRO-2] Preferences: timezone, units, first day of week `feat api web size:M`

## M1: Money demo (due 2027-01-06, 11 tickets)

- [PL-1] API: add money to the wallet `feat api size:S`
- [PL-1] Web: add money form `feat web size:S`
- [PL-2] API: create and lock a pledge `feat api size:M`
- [PL-2] API: EqualSplit payout policy and per-occurrence shares `feat api size:S`
- [PL-2] Web: create pledge screen `feat web size:M`
- [PL-3] Share preview before locking (API and UI) `feat api web size:S`
- [PL-4] API: pledge progress `feat api size:S`
- [PL-4] Web: pledge progress screen `feat web size:S`
- [PL-5] API: ledger history and append-only entries `feat api size:M`
- [PL-5] Web: money history list `feat web size:S`
- [PL-8] Money stake on/off setting `feat api web size:M`

## M2: Settled and deployed (due 2027-01-09, 8 tickets)

- [QU-6] API: completion % and streaks `feat api size:S`
- [QU-6] Web: stats on quest and profile `feat web size:S`
- [ST-1] Worker: nightly settlement job `feat api size:M`
- [ST-1] Test: check-in vs settlement race `feat api size:S`
- [ST-2] API: makeups merged into tomorrow `feat api size:M`
- [ST-3] API: catch-up refunds `feat api size:M`
- [ST-5] API: safe makeup merges `feat api size:M`
- [ST-6] API: pledge close `feat api size:S`

## M4: Photos and AI (due 2027-01-19, 9 tickets)

- [ST-4] API: rollover into the next pledge `feat api size:M`
- [ST-7] API: emergency unlock with cooldown and fee `feat api size:M`
- [ST-7] Web: emergency unlock flow `feat web size:S`
- [VE-1] API: save a calibration `feat api size:S`
- [VE-1] Web: calibration with camera and location `feat web size:M`
- [VE-2] API: challenge code and location check `feat api size:S`
- [VE-2] Worker: PhotoVerifier with the AI match `feat api ai size:M`
- [VE-2] Web: live camera check-in `feat web size:M`
- [VE-6] Plain-language rejection reasons `feat api web size:S`

## M5: Helpers and groups (due 2027-01-24, 32 tickets)

- [QU-8] Occurrence note (API and UI) `feat api web size:S`
- [SCR-1] API: screen-time stake on a pledge `feat api size:S`
- [SCR-1] Web: screen-time stake toggle and categories `feat web size:S`
- [SCR-2] API: compute today's entertainment limit `feat api size:S`
- [SCR-2] Web: morning limit banner `feat web size:S`
- [SCR-3] Web: set-the-limit instructions per platform `feat web size:S`
- [SCR-4] API: lift the limit when today and makeups are done `feat api size:S`
- [SCR-6] API: GET /me/screen-time-policy `feat api size:S`
- [HE-1] API: helper registry with General AI fallback `feat api size:S`
- [HE-1] Web: render the helper for each task type `feat web size:S`
- [HE-2] Web: helper loading, error and small-screen states `feat web size:S`
- [GYM-1] API: rule-based exercise suggestions `feat api size:M`
- [GYM-1] Web: muscle group picker and suggestions `feat web size:S`
- [GYM-2] Web: in-app form videos, lazy loaded `feat web size:S`
- [GYM-3] API: log, edit and delete sets `feat api size:S`
- [GYM-3] Web: set logging with optimistic updates `feat web size:M`
- [GYM-4] API: previous lifts and progression hints `feat api size:M`
- [GYM-4] Web: show last numbers and prefill weight `feat web size:S`
- [GYM-5] Swap, search and custom exercises `feat api web size:M`
- [GYM-9] Gym helper works with the money stake off `feat api web size:S`
- [JOB-1] Web: internship sources with filter `feat web size:S`
- [JOB-2] API: log applications `feat api size:S`
- [JOB-2] Web: log application form and counter `feat web size:S`
- [JOB-3] API: complete the quest at the target count `feat api size:S`
- [COOK-1] API: recipe quiz with Claude, fallback and cache `feat api ai size:M`
- [COOK-1] Web: cooking quiz `feat web size:S`
- [COOK-2] Web: skip the quiz and show quick picks `feat web size:S`
- [COOK-3] Web: cook mode `feat web size:S`
- [AI-1] API: General AI plan with limits and safety `feat api ai size:M`
- [AI-1] Web: AI plan view `feat web size:S`
- [AI-2] Tickable checklist that persists `feat api web size:S`
- [PRO-6] Dietary needs setting `feat api web size:S`

## M6: v1.0 (due 2027-01-26, 1 tickets)

- [NOTIF-3] Worker: delete check-in photos after 30 days `feat api size:S`

M3 (Scale) and M7 (Terraform) have no story tickets: their work is engineering tasks from the plan, ticketed on those days.
