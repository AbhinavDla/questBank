# Roadmap

When each [PRD](prd.md) story ships. Story IDs refer to `docs/stories.md`.

## Milestones

The app is built in **vertical slices**: each milestone works end to end (database, API, UI) instead of finishing the whole backend first. 42 days at 3 hours a day, about 126 hours. Dates match the curriculum.

| Milestone | Dates | Tag | Contents |
|---|---|---|---|
| **M0: First slice** | Dec 24 to Jan 7 | v0.1.0 | Money and ledger domain test-first (Dec 25). FastAPI in Docker (Dec 26), database layer (Dec 27). Sign-up, login, profile (Dec 28 to 29): AUTH-1 to 4, AUTH-8. Production foundations incl. login rate limiting (Dec 30). Preferences, tasks, occurrences and the Today API (Dec 31 to Jan 1): PRO-2, QU-1 to 3, QU-5. React login, register, profile (Jan 2 to 3): PRO-1. Tasks and Today screens, PWA on the phone (Jan 4 to 5): QU-1 to 5 UI. Honor and timer verification (Jan 6 to 7): VE-5, VE-4 (basic). |
| **M1: Money demo** | Jan 8 to 11 | v0.2.0 | AI PR reviewer and web CI (Jan 8). Ledger in Postgres and the pledge API (Jan 9): PL-1 to 5. Payouts and the race test (Jan 10). Pledge screen and Playwright smoke test (Jan 11): PL-3/4 UI. |
| **M2: Settled and deployed** | Jan 12 to 14 | | Nightly settlement, makeups, catch-up refunds (Jan 12): ST-1 to 3, ST-5, ST-6. Staging and production on AWS with a rollback drill (Jan 13). Money screens and progress (Jan 14): QU-6. |
| **M3: Scale** | Jan 15 to 19 | v0.3.0 | Capacity estimate, SLOs, baseline load test (Jan 15). Indexes, pagination, pooling, backups (Jan 16). Postgres job queue, outbox and worker service (Jan 17). Redis cache and shared rate limits (Jan 18). Stateless API behind the ALB, autoscaling, alarms, game day (Jan 19). Meets the **Scale and reliability** requirements in prd.md. |
| **M4: Photos and AI** | Jan 20 to 24 | v0.4.0 | Challenges, location, S3 (Jan 20). Camera, calibration, check-in (Jan 21): VE-1. AI photo checker in the worker (Jan 22): VE-2, VE-6. Evals, LeetCode, timer photos (Jan 23): VE-3, VE-4. Emergency unlock, rollover, freeze days (Jan 24): ST-7, ST-4, FAIR-1. |
| **M5: Helpers and groups** | Jan 25 to 29 | | ICS import, AI task suggestions, screen-time stake (Jan 25): CAL-2/3, SCR-1 to 4, SCR-6. Helper system and gym backend (Jan 26): HE, GYM-1, GYM-3/4. Gym UI (Jan 27): GYM-2, GYM-5. Internship, cooking and AI helpers (Jan 28): JOB, COOK, AI. Groups (Jan 29): GRP-1 to 3, GRP-5, first to cut if behind. |
| **M6: v1.0** | Jan 30 to 31 | v1.0.0 | E2E tests from the persona scenarios, polish pass, README, photo cleanup (NOTIF-3) (Jan 30). Production readiness review and final load test; ship (Jan 31). |
| **M7: Infrastructure as code** | Feb 1 | v1.1.0 | The whole AWS setup in Terraform: state in S3, `terraform plan` in CI, destroy and rebuild staging from code. |
| **Buffer** | Feb 2 | | Catch-up, retro, interview prep. |
| **M8: The rest** | After M7 | v1.2.0 | Seven more days. Accounts and mail (43), Google (44), reminders (45), themes, order and week (46), stronger proof (47), helper extras (48), profile and summaries (49): the remaining Should and Could stories. |
| **Stretch** | Any day that finishes early, or after Feb 2 | | THEME, GRP-4/6, NOTIF-1/2, CAL-1 (Google OAuth), FAIR-2/3, then the remaining Should/Could stories. |

**Cut order if behind schedule** (cut from the top first): GRP → THEME → NOTIF-1/2 → CAL → VE-3/VE-4 → FAIR-2 → GYM-6/7 → JOB-4 → COOK-4 → PL-6/7 → SCR-5/7. **Never cut:** tests, ledger correctness, settlement and makeups, AUTH.

**Scope check:** about 54% of stories (53 of 98) are Must, under the ~60% guideline from L03.

## Story ID map to the curriculum template

| Template | This PRD |
|---|---|
| P1 lock a pledge, P2 ledger summary | PL-2, PL-4, PL-5 |
| P3 emergency unlock | ST-3 |
| Q1 repeating task, Q2 Today, Q3 progress and streaks | QU-1, QU-3, QU-6 |
| Q4 nightly settlement | ST-1, ST-2 |
| Q5 task type from title | QU-2 |
| H1 gym suggestions and form videos | GYM-1, GYM-2, GYM-5 |
| H2 log sets with last numbers shown | GYM-3, GYM-4 |
| H3 PRs and progress | GYM-7, GYM-10 |
| H4 internships links and application checklist | JOB-1, JOB-2, JOB-3 |
| H5 cooking quiz | COOK-1, COOK-2 |
| H6 AI helper for any other task | AI-1, AI-2, HE-1 |
| H7 gym helper without a pledge | GYM-9, PL-8 |
| V1 calibrate, V2 live photo | VE-1, VE-2 |
| V3 LeetCode, V4 timer | VE-3, VE-4 |
| V5 helper logs as evidence | VE-8 |
| C1 Google Calendar, C2 .ics link | CAL-1, CAL-2 |
| G1 groups, G2 leaderboard, G3 share lifts | GRP-1/2, GRP-3, GRP-4 |
| P4 screen-time stake (new) | SCR-1 to SCR-7 |
| Q6 makeups and catch-up refunds (new) | ST-2, ST-3, ST-5 |
| P5 rollover (new) | ST-4 |
| freeze days, practice week, appeals (new) | FAIR-1 to FAIR-3 |
| (not in template) | AUTH, PRO, THEME, NOTIF |

## Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Scope is large for ~150 hours | Miss Jan 31 | Vertical slices (something working from Jan 7), strict MoSCoW, cut order above, Feb 2 buffer day; about 4 hours a day from Dec 26 to Jan 7 |
| iPhone PWA camera/GPS quirks | Check-in fails on David's phone | PWA on the real phone from Jan 4 (M0); HTTPS from the Jan 13 deploy |
| AI photo check gives false rejects | User frustration | Eval set of ~30 photos (Jan 23), threshold tuning, "pending review" fallback |
| AI cost creeps | Surprise bill | Caching, daily caps, Haiku where possible, spend alert |
| YouTube videos removed or not embeddable | Broken gym helper | oEmbed check in seed script; written cues fallback |
| wger data is messy | Bad suggestions | Seed only a curated subset (~80 exercises), mapped to our muscle groups |
| Ledger bugs | Wrong money numbers | Test-first ledger, sum-to-zero invariant, simulation, race test |
| Real money expectations | Legal risk | Non-goal stated clearly in the UI and README |
| Makeups, refunds and rollover make settlement complex | Money bugs, slipped schedule | Write the settlement rules as a pure function first, test-first, with a table of cases from ST-1 to ST-6 |
| Screen-time stake is honor-only in v1 | Easy to ignore | Say so plainly; record "I set it"; design the policy API for a v2 native enforcer |
| Consequences feel too harsh | Users quit or burn out | 30-min floor, never essential apps, freeze days, practice week, 48-hour muscle rule |
