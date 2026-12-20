# QuestBank: Product Requirements Document (PRD)
 
| | |
|---|---|
| **Product** | QuestBank |
| **Owner** | David |
| **Status** | Draft v2.0, for review (adds screen-time stakes, makeups, catch-up refunds, rollover, fairness rules) |
| **Last updated** | Dec 20, 2026 |
| **Target release** | First working slice v0.1.0 on Jan 1, 2027 · v1.0 on Jan 19, 2027 (Jan 20 is a buffer day) |
| **Platforms** | Web app (desktop) + installable PWA (iPhone and Android), one React codebase |
 
> **How to read this document.** This file is the short overview: why QuestBank exists, who it's for, the words we use, and a map of every feature. Personas and their end-to-end scenarios are in `docs/personas.md`. The user stories, with Given/When/Then acceptance criteria, are in `docs/stories.md`. Story IDs (like `PL-3`) never change, so tickets, branches and tests can point to them.
 
---
 
## 1. Problem
 
People know what habits they want (read every night, practice an instrument, study, apply to internships, work out, cook instead of ordering out) but nothing happens when they skip them. Habit trackers record streaks, yet breaking a streak costs nothing. Commitment apps add money at stake but stop at a yes/no checkbox: they don't help you actually *do* the task once you've committed to it.
 
**QuestBank** combines two things:
 
1. **Stakes.** You make a pledge for a period and back it with one or both stakes:
   - **Money:** you lock an amount up front, earn it back one piece at a time by completing quests, and forfeit the share of any quest you miss.
   - **Screen time:** if you don't finish a day, your entertainment apps are limited the next day until you finish that day *and* make up what you missed.
 
   A missed task isn't lost straight away: it becomes a **makeup** merged into tomorrow's task, and doing it earns the money back. Check-ins are verified so that cheating is more work than doing the task.
2. **Help.** **A quest can be anything the user types.** Each quest opens a helper. Most quests ("read 20 pages", "practice Spanish", "study for my CS exam") get the **General AI helper**, which makes a plan, a checklist and finds real resources. The most common kinds also get a built-in helper: gym (exercise ideas, form videos, set logging with previous lifts), internships (job boards and an application counter) and cooking (a short quiz that suggests recipes).
 
## 2. Goals and success metrics
 
| # | Goal | How we measure it (v1) |
|---|---|---|
| G1 | Users complete more of the habits they commit to | Weekly quest completion rate ≥ 80% for David over 4 weeks after launch |
| G2 | Cheating is harder than doing the task | 0 known successful fake check-ins on strong-verification quests during dogfooding |
| G3 | Helpers make any task easier to start | ≥ 70% of occurrences (any task type) have the helper opened before check-in |
| G4 | Money math is always correct | Ledger balances to exactly 0 across all accounts in 100% of nightly checks; 0 double payouts |
| G5 | It feels like a real app on a phone | Installed to home screen on iPhone; Lighthouse PWA installable, Accessibility ≥ 90 |
| G6 | It's a portfolio piece | Deployed, tested (CI green), documented (README, ADRs, this PRD), demo video recorded |
 
## 3. Non-goals
 
These are deliberate. They keep v1 shippable by Jan 19.
 
- **No real money moves in v1.** The ledger *tracks* pledges; the actual cash stays in the user's own savings account. Holding and paying out other people's money is regulated money transmission. (Stretch: Plaid sandbox to *show* the savings balance; Stripe test mode deposits.)
- **No native iOS/Android app.** The PWA is the phone app. No App Store submission.
- **No app blocking in v1.** A web app can't block other apps: iOS needs a native Swift app with Apple's Family Controls entitlement, and Android needs a native app. The v1 screen-time stake is **honor mode**: QuestBank computes tomorrow's limit and the user sets it in iOS Screen Time or Android Digital Wellbeing. The API exposes the policy (`GET /me/screen-time-policy`) so a native companion app can enforce it in v2.
- **No 100% cheat-proof guarantee.** Verification is tiered and makes cheating costly, not impossible.
- **No separate "fitness tracker" section.** Workout logging lives *inside* a gym quest via the Gym helper (this replaces the earlier plan for a standalone tracker).
- **No two-way calendar sync.** Import only.
- **Helpers are not perfect experts.** They are simple, rule- or data-driven where possible, and **polished**. No meal macros, no AI-generated workout programs in v1, no job-application auto-fill.
- **No live YouTube search.** Form videos come from a curated list of about 30 video IDs.
- **No social feed, chat or comments.**
- **No paid tiers, ads or payments of any kind.**
 
## 4. Personas
 
Profiles and end-to-end Given/When/Then scenarios are in [personas.md](personas.md).
 
| Persona | In one line | Stake |
|---|---|---|
| David, the committed builder (primary) | Many goals at once, wants real stakes | Money |
| Maya, the custom-habit user | Her habits fit no template | Money |
| Sam, the stakes-shy friend | Won't put money in | Screen time |
| Alex, the first-time habit builder | Never kept a habit before | Practice week, then money |
| Omar, the privacy-careful traveler | Changing time zones, careful with data | Money |
| Nina, the calendar planner | Her week is already in Google Calendar | Money |
| Priya, the competitive friend (stretch) | Motivated by friends | Screen time |
 
## 5. Glossary
 
| Term | Meaning |
|---|---|
| **Quest** | Anything the user wants to do on a schedule, typed in their own words, e.g. "Read 20 pages" every day or "Study for CS exam" Mon/Wed/Fri. |
| **Occurrence** | One instance of a quest on one date, e.g. "Read 20 pages on Wed Jan 14". This is what gets checked in, helped, and paid out. |
| **Task type** | Which helper a quest gets: `gym`, `internships`, `cooking`, or `general` (everything else, which is most quests). |
| **Helper** | The panel that opens when you tap an occurrence: exercise picker + set logger, job sources + application log, recipe quiz, or AI plan. |
| **Pledge** | A commitment for a period (7 to 60 days) to a set of quests, backed by one or both stakes. |
| **Stake** | What the user loses for missing: **money** (an amount locked in the ledger) and/or **screen time** (a next-day limit on entertainment apps). Built as one `Stake` interface with `MoneyStake` and `ScreenTimeStake`. |
| **Share** | The part of a pledge attached to one occurrence (equal split by default). |
| **Makeup** | A missed occurrence carried over to the next day only, merged into that day's task by the task's helper (e.g. 10 + 10 internships = 20 tomorrow). |
| **At risk** | A missed share waiting one day for its makeup. Done → earned back. Not done → forfeited. |
| **Catch-up refund** | Earning back a missed share by finishing its makeup. |
| **Day completion** | Completed ÷ scheduled occurrences for one day, not counting excused or frozen ones. Decides the screen-time limit. |
| **Earned back** | Shares from completed occurrences and completed makeups. |
| **Forfeited** | Shares whose makeup was also missed. At the end of a pledge, forfeited money can **roll over** once into the next pledge if it starts within 7 days; otherwise it's gone for good (the user decides offline what to do with it, e.g. donate it). |
| **Rollover** | Forfeited money added to the next pledge's locked amount, so it can be earned back one more time. |
| **Freeze day** | A day declared ahead of time with no stakes (sick, travel). 2 per month. |
| **Practice week** | A new user's first 7 days: everything works, but no stakes apply. |
| **Appeal** | A one-tap override of an AI photo rejection, 3 per month. |
| **Ledger** | An append-only, double-entry record of every money movement between accounts (`wallet`, `locked`, `at_risk`, `earned_back`, `forfeited`, `rollover_pending`, `gone`). |
| **Verification tier** | How a check-in is proven: **strong** (live photo + GPS + one-time code + AI check, or an API check), **medium** (in-app timer + photos), **honor**. |
| **Calibration** | The first-time setup of a photo quest: a reference photo and GPS location of a place, e.g. the library or the gym entrance. |
| **Settlement** | The nightly job that marks unfinished occurrences as missed, creates their makeups, moves shares to at risk or forfeited, and computes tomorrow's screen-time limit. |
| **Emergency unlock** | The deliberately annoying way to end a pledge early and get the money (and screen time) back. |
 
---
 
## 6. Documents
 
**Day 2 (requirements):** `docs/prd.md` (this file), `docs/personas.md` and `docs/stories.md`.
 
Later docs, each written on its own day: `docs/api.md`, `docs/architecture.md`, `docs/adr/`, `docs/specs/stakes-and-makeups.md`, `docs/security/threat-model.md`, `docs/specs/helpers.md`, `docs/roadmap.md`. See CLAUDE.md for what each holds.
 
## 7. Feature map
 
Every epic, its priority, and where its stories live. Priority key: **Must** = v1 is useless without it · **Should** = important, ship if time allows · **Could** = nice to have · **Stretch** = after Musts and Shoulds · **Won't** = not in v1.
 
| Code | Epic | Priority | Stories | File |
|---|---|---|---|---|
| AUTH | Sign up and log in | Must | 8 | [stories.md](stories.md#auth-sign-up-and-log-in) |
| QU | Quests and the Today view | Must | 8 | [stories.md](stories.md#qu-quests-and-the-today-view) |
| PL | Pledges and the ledger | Must | 8 | [stories.md](stories.md#pl-pledges-and-the-ledger) |
| SCR | Screen-time stake | Must / Should | 7 | [stories.md](stories.md#scr-screen-time-stake) |
| ST | Settlement, makeups, catch-up refunds and rollover | Must | 7 | [stories.md](stories.md#st-settlement-makeups-catch-up-refunds-and-rollover) |
| FAIR | Fairness and safety valves | Should | 3 | [stories.md](stories.md#fair-fairness-and-safety-valves) |
| VE | Verification | Must | 8 | [stories.md](stories.md#ve-verification) |
| HE | Task helpers (framework) | Must | 3 | [stories.md](stories.md#he-task-helpers-framework) |
| GYM | Gym helper | Must | 10 | [stories.md](stories.md#gym-gym-helper) |
| JOB | Internship helper | Must | 5 | [stories.md](stories.md#job-internship-helper) |
| COOK | Cooking helper | Must | 5 | [stories.md](stories.md#cook-cooking-helper) |
| AI | General AI helper | Must | 3 | [stories.md](stories.md#ai-general-ai-helper) |
| PRO | Profile and settings | Must / Should | 6 | [stories.md](stories.md#pro-profile-and-settings) |
| NOTIF | Reminders and data retention | Must / Stretch | 3 | [stories.md](stories.md#notif-reminders-and-data-retention) |
| CAL | Calendar import | Should | 3 | [stories.md](stories.md#cal-calendar-import) |
| THEME | UI customization presets | Stretch | 5 | [stories.md](stories.md#theme-ui-customization-presets) |
| GRP | Groups and leaderboards | Stretch | 6 | [stories.md](stories.md#grp-groups-and-leaderboards) |
 
**Total:** 98 stories. See [roadmap.md](roadmap.md) for when each ships.
 
## 8. Non-functional requirements
 
| Area | Requirement (testable) |
|---|---|
| **Money correctness** | Integer cents only. Every ledger transaction sums to 0. A nightly check asserts all accounts sum to 0. Check-in, settlement, makeup refunds, rollover and unlock are idempotent. A 7-day simulation test (with misses, makeups, a freeze day and a rollover) runs in CI. |
| **Security** | Argon2id; httpOnly Secure cookies; CSRF protection on state-changing requests; login rate limit; every endpoint checks ownership (tested); secrets only in env vars / AWS secrets; OAuth tokens encrypted at rest; dependencies scanned in CI. |
| **Privacy** | Photos private with signed URLs that expire in ≤ 10 minutes; EXIF stripped; verification photos deleted after 30 days; GPS coordinates stored only for calibration and check-in, never shown to others; group views never expose money. |
| **Performance** | API p95 < 300 ms for non-AI endpoints; Today interactive in < 3 s on a mid-range phone over 4G; gym suggestions < 1 s; AI helpers about 10 s at most, with a visible progress state. |
| **Reliability** | AI failures degrade gracefully (cache, rule-based fallback, pending review). Settlement job retries safely. Errors reported to Sentry. |
| **Accessibility** | Lighthouse Accessibility ≥ 90 on Today, Occurrence and Profile; keyboard navigable; labels on all controls; AA contrast. |
| **Mobile / PWA** | Installable on iPhone and Android; full-screen standalone; camera and GPS work over HTTPS; layouts work from 375 px to 1440 px. |
| **Time** | All dates computed in the user's timezone; settlement at 03:00 local per user; DST changes and travel (timezone change mid-pledge) covered by tests. |
| **Wellbeing** | Screen-time limits never go below 30 min (15 in opt-in hardcore) and never touch calls, messages, maps, school, health or banking. Gym makeups never double a split or retrain a muscle within 48 hours. |
| **Extensibility** | New stakes implement `Stake`; new task types implement `TaskHelper` (including `merge_makeup`). Adding either needs no changes to settlement or the ledger. |
| **AI cost** | Per-user daily caps; Haiku for classification, Sonnet for vision and recipes; all AI answers cached; monthly spend alert. |
| **Quality** | CI runs ruff, mypy, pytest, Vitest and Playwright on every PR; domain layer ≥ 80% test coverage; every story ID above has at least one test referencing it. |
| **Observability** | Structured logs with request IDs; CloudWatch for the API; AI calls logged with latency, tokens and outcome (no photo bytes in logs). |
 
## 9. Key screens
 
1. **Login / Sign up / Reset password**
2. **Onboarding** (timezone, units, stake choice, practice week, first quest)
3. **Today** (progress ring, money at stake, screen-time banner, occurrence cards with merged makeups)
4. **Occurrence page** (helper on top, check-in below)
   - Gym helper: muscle-group chips → "repeat last workout" or fresh suggestions → exercise cards (video facade, previous lifts + hint, set logger, swap)
   - Internship helper: source cards with filters → application log with counter
   - Cooking helper: quiz → 3 recipe cards → cook mode
   - General helper: plan, checklist, links
5. **Check-in flows** (calibration, live camera + code, timer, honor)
6. **Quests list + New/Edit quest**
7. **Week view** (Should)
8. **Pledges** (wallet, new pledge with stake choice and share preview, pledge detail with at-risk and rollover, history, emergency unlock)
8b. **Screen time** (today's limit and why, phone setup steps, "I set it", history)
8c. **Freeze days** (calendar to declare, freezes left)
9. **Profile** (stats, unlock history, workout history, applications, saved recipes)
10. **Settings** (preferences, connected accounts, security, export/delete, Appearance *(stretch)*)
11. **Groups** *(stretch)* (list, group detail with leaderboard and lifts tab, invite)
 
## 10. Open questions
 
1. **Money that's finally gone:** should the app suggest what to do with it (e.g. "donate to a charity you pick")? *Proposed: track only in v1; show a note.*
2. **Honor quests in pledges:** allowed with an acknowledgement (current spec) or not allowed at all?
3. **Gym check-in vs. workout log:** VE-8 flags a gym check-in with no sets logged. Should logging sets be *required* instead? (Stronger proof, more friction.)
4. **Groups timing:** groups are planned for Jan 18 but stay a stretch in priority. *Proposed: build them on Jan 18 only if M4 finished on time; otherwise spend Jan 18 on polish and move groups after Jan 20.*
5. **Week start and settlement time:** fixed 03:00 local, or user-configurable for night owls?
6. **Pledges with no stakes:** should a user be able to run a pledge with neither money nor screen time after the practice week, or must they pick at least one?
 
## 11. Future ideas (not in v1)
 
- Real deposits via Stripe test mode, Plaid sandbox balance view
- Calendar write-back; push reminders before a quest is due
- More helpers: study (spaced repetition), running (Strava import), sleep, reading (book log)
- AI workout program generator based on days per week (from the original plan)
- Group challenges with shared pot; friend nudges
- **Native companion apps** (Swift with Family Controls on iOS, Kotlin on Android) that enforce the screen-time limit automatically from `GET /me/screen-time-policy`
- Native wrapper (Capacitor) for App Store distribution
- Live YouTube search for exercises not in the curated list