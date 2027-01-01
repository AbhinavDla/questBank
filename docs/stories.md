# User stories
 
Part of the [PRD](prd.md). Every story has an ID (like `PL-3`) that never changes, so tickets, branches and tests can point to it. Each story has Given/When/Then acceptance criteria; each criterion becomes at least one test.
 
Priority key: **Must**, **Should**, **Could**, **Stretch**, **Won't**.
 
**Areas:** [Accounts](#accounts) · [Tasks](#tasks) · [Pledges and money](#pledges-and-money) · [Screen time](#screen-time) · [Settlement and fairness](#settlement-and-fairness) · [Verification](#verification) · [Task helpers](#task-helpers) · [Profile, reminders and calendar](#profile-reminders-and-calendar) · [Stretch: customization and groups](#stretch-customization-and-groups)
 
---
 
## Accounts
 
### AUTH: Sign up and log in
 
**Why:** Every pledge, photo and workout belongs to one person and must stay private.
 
**Rules**
- Email + password. Passwords hashed with Argon2id; minimum 10 characters.
- Session in an httpOnly, Secure, SameSite=Lax cookie. No tokens in localStorage.
- Login is rate-limited: 5 failed attempts per email per 15 minutes.
- Errors never reveal whether an email is registered.
 
| ID | Story | Priority |
|---|---|---|
| AUTH-1 | As a new user, I want to sign up with my email and a password, so that my data is saved to my own account. | Must |
| AUTH-2 | As a returning user, I want to log in, so that I can see my quests on any device. | Must |
| AUTH-3 | As a user, I want to log out, so that nobody else on this device can use my account. | Must |
| AUTH-4 | As a user, I want to stay logged in on my phone, so that I don't type my password every time I check in. | Must |
| AUTH-5 | As a user who forgot my password, I want to reset it by email, so that I'm not locked out. | Should |
| AUTH-6 | As a new user, I want a short onboarding, so that I set my timezone and create my first quest in under 2 minutes. | Should |
| AUTH-7 | As a user, I want to sign in with Google, so that I don't need another password. | Could |
| AUTH-8 | As a user, I want any page I open while logged out to send me to login and back, so that links still work. | Must |
 
**Acceptance criteria**
 
**AUTH-1 Sign up**
- **Given** I'm on the sign-up page, **when** I submit a valid, unused email and a 10+ character password, **then** my account is created, I'm logged in, and I land on onboarding.
- **Given** an account already exists for that email, **when** I sign up with it, **then** I see "Couldn't create an account with those details" and no second account is created.
- **Given** a password shorter than 10 characters, **when** I submit, **then** the form shows "Password must be at least 10 characters" and nothing is sent to the server.
- **Given** a malformed email like `david@`, **when** I submit, **then** I see "Enter a valid email".
- **Given** I sign up, **when** the account is stored, **then** the database holds an Argon2id hash and never the plain password.
 
**AUTH-2 Log in**
- **Given** a registered account, **when** I enter the right email and password, **then** I'm taken to Today and an httpOnly session cookie is set.
- **Given** a wrong password, **when** I submit, **then** I see "Email or password is incorrect" (the same message as for an unknown email).
- **Given** 5 failed attempts for one email in 15 minutes, **when** I try a 6th time, **then** I get "Too many attempts, try again in 15 minutes" (HTTP 429), even with the right password.
 
**AUTH-3 Log out**
- **Given** I'm logged in, **when** I tap Log out, **then** my session is deleted on the server, the cookie is cleared, and I'm on the login page.
- **Given** I've logged out, **when** I press Back, **then** I can't see any of my data.
 
**AUTH-4 Stay logged in**
- **Given** I logged in on my phone 10 days ago, **when** I open the app, **then** I'm still logged in (session lifetime 30 days, sliding).
- **Given** my session expired, **when** I open the app, **then** I'm sent to login, and after logging in I return to the page I tried to open.
 
**AUTH-5 Reset password**
- **Given** I request a reset for any email, **when** I submit, **then** I always see "If that email has an account, we sent a link."
- **Given** a reset link, **when** I open it within 30 minutes and set a new valid password, **then** the password changes and all my other sessions are logged out.
- **Given** a reset link that is older than 30 minutes or already used, **when** I open it, **then** I see "This link has expired" and can request a new one.
 
**AUTH-6 Onboarding**
- **Given** I just signed up, **when** onboarding starts, **then** it asks, in order: timezone (pre-filled from the browser), units (lb/kg), which stakes I want (money, screen time, both, or none for now), and my first quest. It explains that my first 7 days are a practice week with no stakes.
- **Given** I skip onboarding, **when** I land on Today, **then** I see an empty state with a "Create your first quest" button, and defaults are used (browser timezone, lb, no stakes yet).
 
**AUTH-7 Google sign-in (Could)**
- **Given** I tap "Continue with Google" and approve, **when** Google returns my verified email, **then** I'm logged in to the account with that email, or a new one is created.
 
**AUTH-8 Protected pages**
- **Given** I'm logged out, **when** I open `/quests/123`, **then** I'm sent to `/login?next=/quests/123`, and after login I'm returned there.
- **Given** I'm logged in as user A, **when** I request user B's quest by ID through the API, **then** I get 404 (not 403, so IDs don't leak).
 
---
 
## Tasks
 
### QU: Quests and the Today view
 
**Why:** Quests are the habits; occurrences are the daily to-dos. Today is the screen the user opens most.
 
**Rules**
- A quest has: title, task type (auto-detected, user can change), schedule (specific weekdays, every day, or N times per week), verification method, optional notes, active/archived.
- Occurrences are generated for each scheduled date in the user's timezone, at least 14 days ahead.
- An occurrence's status: `pending` → `completed` | `missed` | `excused` (excused only through emergency unlock or a deleted quest before its date).
- **The title is free text: a user can make a task out of anything.** The task type only picks which helper opens; any title works, and unrecognised ones get the General AI helper.
- Task type is detected from the title with keyword rules first (e.g. gym, lift, push day, workout → `gym`; apply, internship, application → `internships`; cook, meal prep, eat healthy → `cooking`); anything else is `general`. When the rules return `general`, an AI classifier may suggest a type (Should).
 
| ID | Story | Priority |
|---|---|---|
| QU-1 | As a user, I want to create a quest with a title and a schedule, so that it shows up on the right days. | Must |
| QU-2 | As a user, I want the app to guess the task type from my title, and let me change it, so that the right helper opens. | Must |
| QU-3 | As a user, I want a Today view of everything due today with progress, so that I know what's left. | Must |
| QU-4 | As a user, I want to tap an occurrence to open its helper and check in, so that help and proof are in one place. | Must |
| QU-5 | As a user, I want to edit or archive a quest, so that my plan can change. | Must |
| QU-6 | As a user, I want streaks and completion % per quest and overall, so that I can see my consistency. | Must |
| QU-7 | As a user, I want a week view, so that I can see what's coming. | Should |
| QU-8 | As a user, I want to add a note to a quest's occurrence (e.g. "Arms / Chest+Back"), so that the helper knows today's focus. | Must |
 
**Acceptance criteria**
 
**QU-1 Create a quest**
- **Given** I'm on New quest, **when** I enter "Study for CS exam", pick Mon/Wed/Fri and save, **then** the quest is created and occurrences exist for every Mon/Wed/Fri in the next 14 days.
- **Given** an empty title or no days picked, **when** I save, **then** I see a field error and nothing is created.
- **Given** my timezone is America/New_York, **when** an occurrence is generated for Wed, **then** its date is Wednesday in New York, not UTC.
 
**QU-2 Task type**
- **Given** I type "push day", **when** I pause typing, **then** the type chip shows "Gym" and the verification method defaults to Photo check-in.
- **Given** I type "apply to 10 internships", **then** it shows "Internships" and target 10 is pre-filled.
- **Given** I type "eat healthy / cook at home", **then** it shows "Cooking".
- **Given** I type "practice guitar 30 min", **then** it shows "General".
- **Given** I type something unusual like "call grandma" or "no phone after 11 pm", **then** it's created as General with a suggested verification method, and nothing blocks saving.
- **Given** a wrong guess, **when** I tap the chip and choose another type, **then** my choice is saved and used from then on.
 
**QU-3 Today view**
- **Given** 3 occurrences due today and 1 completed, **when** I open Today, **then** I see 3 cards, a ring showing 33%, and (if the money stake is on) "$10.00 earned today of $30.00 at stake".
- **Given** I have makeups due today, **then** they're merged into today's cards (e.g. "Apply to 20 internships · includes 10 from Mon"), or shown as their own "Makeup" card when nothing of that quest is scheduled today.
- **Given** a screen-time limit is active today, **then** a banner shows "Entertainment limit today: 60 min. Finish today's quests and makeups to remove it."
- **Given** nothing is due today, **then** I see "Nothing due today" and a link to the week view.
- **Given** an occurrence is completed, **then** its card shows a check, the time completed and the verification badge (Strong / Medium / Honor).
- **Given** a slow network, **when** Today loads, **then** skeleton cards appear within 100 ms, never a blank screen.
 
**QU-4 Open an occurrence**
- **Given** a pending occurrence of any type, **when** I tap it, **then** the occurrence page opens with its helper on top (e.g. the General AI helper for "Read 20 pages") and the Check in button below.
- **Given** a completed occurrence, **when** I tap it, **then** the helper is read-only (I can still view logged sets) and Check in is replaced by the proof.
 
**QU-5 Edit and archive**
- **Given** a quest with future pending occurrences, **when** I change its days from Mon/Wed/Fri to Tue/Thu, **then** future pending occurrences not covered by an active pledge are regenerated and past ones are untouched.
- **Given** a quest covered by an active pledge, **when** I try to change its schedule or lower its target (e.g. 10 internships to 3), **then** I see "This quest is in an active pledge. Changes start after it ends." Raising a target is allowed.
- **Given** I archive a quest, **then** it disappears from Today and Quests, but its history and stats remain.
 
**QU-6 Stats**
- **Given** I completed Mon and Wed and missed Fri, **when** I view the quest, **then** completion is 66% (rounded down, so 100% always means all) and current streak is 0, best streak 2.
- **Given** excused occurrences, **then** they don't count for or against completion %.
 
**QU-7 Week view (Should)**
- **Given** I open Week, **then** I see 7 columns (starting on my chosen first day of week) with each occurrence and its status.
 
**QU-8 Occurrence note**
- **Given** any occurrence, **when** I add today's note (e.g. "chapters 4 to 5" on a study quest), **then** its helper uses it (the General AI helper plans around those chapters; the Gym helper reads "Arms" as the muscle groups).
 
---
 
## Pledges and money
 
### PL: Pledges and the ledger
 
**Why:** This is the stake. The math must be exact and auditable.
 
**Rules:** see [PL: Pledges and the ledger](specs/stakes-and-makeups.md#pl-pledges-and-the-ledger) in `docs/specs/stakes-and-makeups.md`.
 
| ID | Story | Priority |
|---|---|---|
| PL-1 | As a user, I want to record how much money I've set aside, so that the app knows what I can pledge. | Must |
| PL-2 | As a user, I want to create a pledge for a period and pick which quests it covers, so that skipping a quest costs me something. | Must |
| PL-3 | As a user, I want to see what each occurrence is worth before I lock, so that I know the stakes. | Must |
| PL-4 | As a user, I want to see my pledge's progress (locked, earned back, forfeited, remaining), so that I know where I stand. | Must |
| PL-5 | As a user, I want a history of every money movement, so that I can trust the numbers. | Must |
| PL-6 | As a user, I want to weight some quests higher than others, so that the hardest habit carries the most money. | Should |
| PL-7 | As a user, I want a summary when my pledge ends, so that I can see how I did and start the next one. | Should |
| PL-8 | As a user who won't put money in, I want to turn the money stake off, so that I use quests and helpers (and screen time, if I choose) without money. | Must |
 
**Acceptance criteria**
 
**PL-1 Set aside money**
- **Given** my wallet is $0.00, **when** I add $100.00, **then** my wallet shows $100.00 and the ledger has one transaction: `external → wallet` +10000 cents.
- **Given** I type `12.345`, **when** I submit, **then** I see "Use at most 2 decimal places" and nothing is recorded.
- **Given** I type a negative or zero amount, **when** I submit, **then** it's rejected.
- **Given** I'm adding money, **when** the form is shown, **then** it states: "QuestBank doesn't hold real money. Move this amount into a savings account you won't touch."
 
**PL-2 Create and lock a pledge**
- **Given** a $100.00 wallet and a "Practice guitar 30 min" quest scheduled Mon/Wed/Fri, **when** I pledge $60.00 from Mon Jan 5 to Sun Jan 18 covering that quest, **then** the pledge is active, `wallet` drops to $40.00, `locked` rises to $60.00, and 6 occurrences each get a $10.00 share.
- **Given** I already have an active pledge, **when** I try to lock another, **then** I see "You already have an active pledge."
- **Given** a pledge with 12 occurrences of $50.00, **when** I complete one, **then** $4.16 or $4.17 moves from locked to earned back, and all 12 shares add up to exactly $50.00.
- **Given** a $40.00 wallet, **when** I try to pledge $60.00, **then** I see "You only have $40.00 available" and nothing changes.
- **Given** a pledge period with 0 scheduled occurrences for the chosen quests, **when** I try to lock, **then** I see "These quests have no days in this period."
- **Given** I double-tap Lock, **when** two identical requests arrive (same idempotency key), **then** only one pledge is created.
- **Given** a locked pledge, **when** I try to change its amount, dates or quests, **then** the API returns 409 "Locked pledges can't be edited."
 
**PL-3 Preview shares**
- **Given** I'm creating a $50.00 pledge over 3 occurrences, **when** the preview shows, **then** it lists $16.66, $16.67, $16.67 (or the documented remainder rule) and the total is exactly $50.00.
 
**PL-4 Pledge progress**
- **Given** a $60.00 pledge where 2 occurrences were completed and 1 missed, **when** I open the pledge, **then** I see Earned back $20.00, Forfeited $10.00, Still locked $30.00, and a progress bar at 50% of the period.
- **Given** an occurrence was missed yesterday and its makeup is due today, **then** the pledge also shows "At risk $10.00 · make it up today" with a link to the makeup.
 
**PL-5 Ledger history**
- **Given** any sequence of actions, **when** I sum all entries across all of my accounts, **then** the total is exactly 0.
- **Given** I open History, **when** it loads, **then** each row shows date, description ("Practice guitar, Wed Jan 7: earned back"), amount and the account it moved between, newest first.
- **Given** any ledger entry, **when** any code path tries to UPDATE or DELETE it, **then** the database rejects it (enforced by a trigger or by permissions, and covered by a test).
 
**PL-6 Weighted policy (Should)**
- **Given** "Study for CS exam" weight 2 and "Read 20 pages" weight 1, both daily for 7 days, and a $42.00 pledge, **when** I lock, **then** each study occurrence is worth $4.00 and each reading occurrence $2.00.
 
**PL-7 End-of-pledge summary (Should)**
- **Given** a pledge's last day has settled, **when** I open the app, **then** I see a summary card (completion %, earned back, forfeited, makeups done, best streak) and a "Start a new pledge" button pre-filled with the same quests.
- **Given** the summary shows forfeited money, **then** it says "$10.00 will roll into your next pledge" (see ST-4).
 
**PL-8 Money stake off**
- **Given** the money stake is off in my settings, **when** I use the app, **then** money UI (wallet, amounts, shares) is hidden everywhere and quests, check-ins, helpers and the screen-time stake still work.
- **Given** I have an active pledge with a money stake, **when** I try to turn the money stake off, **then** I'm told "Finish or unlock your active pledge first."
 
---
 
## Screen time
 
### SCR: Screen-time stake
 
**Why:** Some users won't put money in. Losing entertainment time is a consequence that still hurts, without any money involved.
 
**Rules:** see [SCR: Screen-time stake](specs/stakes-and-makeups.md#scr-screen-time-stake) in `docs/specs/stakes-and-makeups.md`.
 
| ID | Story | Priority |
|---|---|---|
| SCR-1 | As a user who won't put money in, I want to back my pledge with screen time instead, so that missing a day still has a real consequence. | Must |
| SCR-2 | As a user, I want the app to tell me each morning how much entertainment time I get today and why, so that I know my consequence. | Must |
| SCR-3 | As a user, I want step-by-step instructions to set the limit on my phone, so that I can apply it in under a minute. | Must |
| SCR-4 | As a user, I want the limit lifted as soon as I finish today's quests and yesterday's makeups, so that I can earn my time back the same day. | Must |
| SCR-5 | As a user who wants it harder, I want an opt-in hardcore mode, so that a bad day costs more. | Should |
| SCR-6 | As a future native app, I want an API that returns today's screen-time policy, so that I can enforce it automatically. | Must (API) / Won't in v1 (native app) |
| SCR-7 | As a user, I want a screen-time history (days limited, days unlimited), so that I see my discipline improve. | Should |
 
**Acceptance criteria**
 
**SCR-1 Turn it on**
- **Given** I'm creating a pledge, **when** I turn on the screen-time stake, **then** I see which app categories are limited (social, video, games), which are never limited (calls, messages, maps, school, health, banking), and that v1 relies on me setting the limit myself.
- **Given** a pledge with only the screen-time stake, **then** no wallet or money amount is needed.
 
**SCR-2 Morning limit**
- **Given** yesterday I completed 3 of 5 occurrences (60%), **when** I open the app today, **then** I see "Entertainment limit today: 60 min, because yesterday was 60% done."
- **Given** yesterday was 40%, **then** today's limit is 30 min. With hardcore mode on, it's 15 min.
- **Given** yesterday was 100%, nothing was due, or it was a freeze day, **then** today is unlimited and no banner shows.
- **Given** the practice week, **then** limits are computed and shown as "would be 60 min" but not applied.
 
**SCR-3 Set it on my phone**
- **Given** a limit today, **when** I tap "How do I set this?", **then** I see steps for my platform (detected from the browser), and an "I set it" button that records the time.
- **Given** I haven't tapped "I set it" by noon, **then** the banner stays highlighted (and a push reminder is sent if reminders are on).
 
**SCR-4 Lift the limit**
- **Given** a 60-minute limit today and 1 makeup from yesterday, **when** I complete all of today's occurrences and the makeup, **then** the limit is lifted, I see "Unlimited again. You can remove today's limit", and `GET /me/screen-time-policy` returns `lifted_at`.
- **Given** I complete today's occurrences but not the makeup, **then** the limit stays.
- **Given** today ends with 70% complete, **then** tomorrow's limit is 60 min (computed from today, not stacked on top of today's).
 
**SCR-5 Hardcore (Should)**
- **Given** hardcore mode is on and a day is under 50%, **then** the next day's limit is 15 min. Turning hardcore off takes effect after the active pledge ends.
 
**SCR-6 Policy API**
- **Given** I'm logged in, **when** a client calls `GET /me/screen-time-policy`, **then** it returns today's date, `limit_minutes` (or `null` for unlimited), the categories, what lifts it, and `lifted_at` if lifted.
- **Given** another user's session, **then** it can't read my policy.
 
**SCR-7 History (Should)**
- **Given** I open Profile → Screen time, **then** I see a calendar of days marked unlimited, 60, 30 or 15, and my count of unlimited days this month.
 
---
 
## Settlement and fairness
 
### ST: Settlement, makeups, catch-up refunds and rollover
 
**Why:** Missing a quest has to cost something, but one bad day shouldn't wreck a week. A missed task gets one more day as a **makeup**, merged into tomorrow's task so it stays safe and sensible. Doing it earns the money back; skipping it twice forfeits the share, and forfeited money rolls into the next pledge.
 
**Rules:** see [ST: Settlement, makeups, catch-up refunds and rollover](specs/stakes-and-makeups.md#st-settlement-makeups-catch-up-refunds-and-rollover) in `docs/specs/stakes-and-makeups.md`.
 
| ID | Story | Priority |
|---|---|---|
| ST-1 | As a user, I want missed occurrences settled automatically each night, so that stakes are real without me doing anything. | Must |
| ST-2 | As a user, I want a missed task to come back tomorrow as a makeup merged into tomorrow's task, so that one bad day doesn't ruin my week. | Must |
| ST-3 | As a user, I want my missed money refunded when I finish the makeup, so that catching up is worth it. | Must |
| ST-4 | As a user, I want forfeited money to always roll into my next pledge, so that I can keep working to earn it back. | Must |
| ST-5 | As a user, I want makeups to be safe and sensible for any task (capped counts, no doubled workouts), so that catching up doesn't hurt me. | Must |
| ST-6 | As a user, I want my pledge to close itself after its last makeups settle, so that all money is accounted for. | Must |
| ST-7 | As a user with a genuine emergency, I want to end my pledge early, so that I can get my money and screen time back, but only through a process annoying enough that I won't use it casually. | Must |
 
**Acceptance criteria**
 
**ST-1 Nightly settlement**
- **Given** an occurrence dated yesterday (my timezone) that is still pending, **when** settlement runs at 03:00 my time, **then** it's marked missed, its share moves `locked → at_risk`, and a makeup is created for today.
- **Given** the job runs twice for the same night, **then** nothing is settled twice (idempotent; covered by a test).
- **Given** a check-in and settlement happen at the same instant, **then** exactly one of them wins (row lock), and the share moves only once (race test).
- **Given** a frozen or excused occurrence, **then** settlement creates no makeup and moves no money.
 
**ST-2 Makeups**
- **Given** I missed "Apply to 10 internships" on Mon and have the same quest on Tue, **when** I open Today on Tue, **then** I see one card "Apply to 20 internships · includes 10 from Mon".
- **Given** I missed a quest with no occurrence tomorrow, **then** tomorrow shows a separate "Makeup" card for it.
- **Given** a makeup due Tue that I don't finish, **when** settlement runs Wed 03:00, **then** it's `failed`, its share moves `at_risk → forfeited`, and no new makeup is created.
 
**ST-3 Catch-up refund**
- **Given** Mon had 5 occurrences worth $2.00 each and I completed 4 (80%), **when** I complete all of Tue's occurrences and Mon's makeup on Tue, **then** Mon's missed $2.00 moves `at_risk → earned_back` and my earned back for Mon + Tue equals what 100% on both days would have given.
- **Given** a merged card (20 internships = 10 today + 10 makeup), **when** I've logged 14, **then** today's 10 are counted first; the makeup's share is refunded only when I reach 20.
- **Given** a makeup is completed, **then** the refund appears in History as "Mon makeup done: earned back".
 
**ST-4 Rollover**
- **Given** my pledge closed on Jan 18 with $10.00 forfeited, **when** I lock a new $50.00 pledge on Jan 21, **then** the new pledge's locked amount is $60.00 ($50.00 new + $10.00 rolled over) and the preview says so.
- **Given** my pledge closed with $10.00 forfeited, **when** 30 days pass with no new pledge, **then** the $10.00 is still in `rollover_pending` and I see "$10.00 is waiting for your next pledge."
- **Given** a new pledge with $10.00 rolled over, **when** I forfeit $14.00 in it and it closes, **then** all $14.00 moves to `rollover_pending` and rolls into the pledge after that.
 
**ST-5 Safe merges**
- **Given** Mon Chest+Back missed and Tue Arms, **then** Tue's gym card is "Arms + Chest + Back" with at most 8 suggested exercises.
- **Given** Mon Arms missed and Tue Arms, **then** Tue's card is "Arms" (not doubled), and finishing it completes both and refunds Mon's share.
- **Given** I trained Chest on Sun and missed Chest on Mon, **then** Mon's chest makeup is forgiven: no makeup card, and its share moves `at_risk → earned_back`.
- **Given** a countable makeup that would exceed 2× the target, **then** the merged target is capped at 2×.
- **Given** a once-a-day task (cook at home) missed Mon, **when** I complete Tue's cooking, **then** both Tue's occurrence and Mon's makeup are completed.
 
**ST-6 Pledge close**
- **Given** the last day of a pledge has passed, **then** the pledge shows `closing` until its last makeups settle the next night, then `completed`, with `locked` and `at_risk` for that pledge at exactly $0.00 and earned back moved to the wallet.
 
**ST-7 Emergency unlock**
- **Given** an active pledge, **when** I tap Emergency unlock, **then** I must (1) pick a reason, (2) type the sentence "I am choosing to give up on my goal" exactly, and (3) wait a **24-hour cooldown**.
- **Given** the cooldown has passed, **when** I confirm again, **then** a **10% unlock fee** on the remaining locked and at-risk money moves to forfeited, the rest returns to my wallet, any screen-time limit is lifted, tasks up to today become `excused`, makeups are forgiven, later tasks go on without money, my groups are notified ("David unlocked a pledge early", once groups exist), the pledge is `unlocked_early`, and my profile shows the unlock in history.
- **Given** I cancel during the cooldown, **then** the pledge continues as normal.
- **Given** I already used an emergency unlock in the last 30 days, **then** the cooldown is 72 hours.
 
---
 
### FAIR: Fairness and safety valves
 
**Why:** Strict rules only work if real life has an outlet. These keep QuestBank tough but fair, so people don't quit it or reach for emergency unlock.
 
**Rules:** see [FAIR: Fairness and safety valves](specs/stakes-and-makeups.md#fair-fairness-and-safety-valves) in `docs/specs/stakes-and-makeups.md`.
 
| ID | Story | Priority |
|---|---|---|
| FAIR-1 | As a user who's sick or travelling, I want to declare a freeze day ahead of time, so that I'm not punished for real life. | Should |
| FAIR-2 | As a new user, I want a practice week with no stakes, so that I can learn the app and set realistic quests before anything is on the line. | Should |
| FAIR-3 | As a user whose real check-in was wrongly rejected by the AI, I want to appeal, so that I don't lose money to a bad AI call. | Should |
 
**Acceptance criteria**
 
**FAIR-1 Freeze days**
- **Given** it's Mon and I have 2 freezes left this month, **when** I freeze Tue, **then** Tue's occurrences show "Frozen", and Tue has no shares at risk, no makeups and no screen-time limit.
- **Given** it's Tue, **when** I try to freeze Tue (or any past day), **then** I see "Freeze days must be set by the night before."
- **Given** I've used 2 freezes this month, **when** I try a third, **then** I see "No freeze days left until Feb 1."
- **Given** a frozen day, **then** its share is moved to the pledge's other occurrences (re-split with the payout policy), so the pledge total is unchanged.
 
**FAIR-2 Practice week**
- **Given** I signed up today, **then** for 7 days Today shows a "Practice week · day 3 of 7" badge and pledges can't be locked unless I tap "End practice week."
- **Given** the practice week ends, **then** I see a summary of what would have happened and a "Start my first pledge" button.
 
**FAIR-3 Appeals**
- **Given** the AI rejected my photo but GPS and the code passed, **when** I tap Appeal, **then** the check-in is accepted at Medium tier, flagged "Appealed", and my appeals left drop from 3 to 2.
- **Given** GPS or the code failed, **then** Appeal isn't offered.
- **Given** I have 0 appeals left, **then** I see "No appeals left until the 1st."
 
---
 
## Verification
 
### VE: Verification
 
**Why:** Earned-back money must be earned. Each method makes faking it more work than doing it.
 
**Methods (Strategy + Factory: one `Verifier` interface, `VerifierFactory` picks by method)**
 
| Method | Tier | How it works | Default for |
|---|---|---|---|
| **Photo check-in** | Strong | In-app live camera only (no gallery upload) + GPS within 150 m of the calibrated spot + a one-time code shown on screen that must be visible or entered within 2 minutes + an AI check that the photo matches the calibration photo | Gym, any place-based quest |
| **LeetCode** | Strong | Checks the user's public accepted submissions for today via their LeetCode username | "LeetCode" quests |
| **Application log** | Medium | Each logged application needs company, role and a valid job-posting URL; quest completes at the target count | Internships |
| **Meal photo** | Medium | Live in-app photo of the finished meal + AI check that it shows home-cooked food | Cooking |
| **Focus timer** | Medium | In-app timer for N minutes; app must stay open; 2 random live photo prompts during the session | Study, practice, reading |
| **Honor** | Honor | User taps "I did it" and types one sentence about what they did | Anything else |
 
**Rules**
- A check-in is only accepted for an occurrence dated today (user's timezone), before settlement.
- Photos are stored privately (S3 in prod, disk in dev), EXIF metadata stripped, served only via short-lived signed URLs.
- Honor-verified quests can be in a pledge only after the user ticks "I understand this quest is on the honor system."
- Every check-in, accepted or rejected, is recorded as a `verification` row with the reason, for evals and debugging.
 
| ID | Story | Priority |
|---|---|---|
| VE-1 | As a user, I want to calibrate a photo quest once with a reference photo and location, so that later check-ins can be matched. | Must |
| VE-2 | As a user, I want to check in with a live photo at the place, so that I earn back today's share. | Must |
| VE-3 | As a user, I want my LeetCode quest verified automatically from my accepted submissions, so that I don't need screenshots. | Should |
| VE-4 | As a user, I want a focus timer check-in, so that time-based quests can be verified. | Should |
| VE-5 | As a user, I want an honor check-in for quests that can't be proven, so that I can still track them. | Must |
| VE-6 | As a user, I want to know exactly why a check-in was rejected, so that I can fix it. | Must |
| VE-7 | As a user, I want to recalibrate when my place changes (a new gym, a different library), so that I'm not stuck. | Should |
| VE-8 | As a user, I want what I log in a helper (sets, applications) to count as extra evidence, so that my check-in is harder to fake. | Should |
 
**Acceptance criteria**
 
**VE-1 Calibrate**
- **Given** a new photo-check-in quest, **when** I first open it, **then** I'm asked to take a reference photo of the entrance and allow location, and the quest can't be checked in until this is done.
- **Given** I deny location permission, **then** I see how to enable it for my browser and can't finish calibration.
- **Given** calibration succeeds, **then** the reference photo and coordinates are saved and the quest shows "Calibrated."
 
**VE-2 Photo check-in**
- **Given** a calibrated place quest due today (e.g. "Study at the library"), **when** I take a live photo within 150 m, with the current code visible, and the AI says it matches, **then** the occurrence is completed and its share moves `locked → earned_back`.
- **Given** the code was issued more than 2 minutes ago, **when** I submit, **then** it's rejected with "Code expired. Get a new one."
- **Given** I'm 2 km from the calibrated spot, **then** it's rejected with "You're not at your calibrated spot (2.0 km away)."
- **Given** the AI check says the photo doesn't match, **then** it's rejected with "This doesn't look like your calibrated spot" and I can retry.
- **Given** the camera screen, **then** there is no option to pick an existing photo from the gallery.
- **Given** the occurrence is already completed, **when** I submit again, **then** nothing is paid twice and I see "Already checked in."
- **Given** the AI service is down, **when** GPS and code pass, **then** the check-in is held as "Pending review" and auto-approved if the AI check succeeds on retry within 1 hour; otherwise it's accepted at medium tier and flagged.
 
**VE-3 LeetCode (Should)**
- **Given** my LeetCode username is saved and I have 1 accepted submission today, **when** I tap Verify, **then** the occurrence completes.
- **Given** no accepted submissions today, **then** I see "No accepted submissions today yet."
 
**VE-4 Focus timer (Should)**
- **Given** a 60-minute timer quest, **when** I keep the app open for 60 minutes and answer both photo prompts within 60 seconds each, **then** the occurrence completes.
- **Given** I leave the app for more than 2 minutes, **then** the timer pauses and resumes only when I return.
- **Given** I miss a photo prompt, **then** the session fails and I can start over.
 
**VE-5 Honor**
- **Given** an honor quest, **when** I tap "I did it" and type at least 10 characters, **then** the occurrence completes with an Honor badge.
 
**VE-6 Rejection reasons**
- **Given** any rejected check-in, **then** the message names the failed check (code, location, photo match, time window) in plain words, with a Retry button.
 
**VE-7 Recalibrate (Should)**
- **Given** a calibrated quest, **when** I choose Recalibrate, **then** I must wait 24 hours before the new calibration is active (so it can't be used to dodge a check-in today).
 
**VE-8 Helper logs as evidence (Should)**
- **Given** a gym quest, **when** I pass the photo check but have logged 0 sets by settlement, **then** the occurrence is completed but flagged "No workout logged" in my stats.
- **Given** an internships quest, **then** only applications with a valid posting URL count toward the target.
 
---
 
## Task helpers
 
### HE: Task helpers (framework)
 
**Why:** The helper is what makes QuestBank more than a checkbox. All helpers share one interface so new ones are easy to add.
 
**Rules:** see [HE: Task helpers (framework)](specs/helpers.md#he-task-helpers-framework) in `docs/specs/helpers.md`.
 
| ID | Story | Priority |
|---|---|---|
| HE-1 | As a user, I want every quest to open a helper matched to its type, so that I get relevant help. | Must |
| HE-2 | As a user, I want helpers to load fast and never show a blank or broken screen, so that the app feels polished. | Must |
| HE-3 | As a user, I want to regenerate an AI suggestion I don't like, so that I get a better one. | Should |
 
**Acceptance criteria**
 
**HE-1 Right helper**
- **Given** occurrences of type gym, internships, cooking and general, **when** I open each, **then** I see the Gym, Internship, Cooking and General AI helper respectively.
- **Given** a task type with no registered helper (e.g. a future `study` type), **then** the General AI helper opens instead of an error.
 
**HE-2 Polished states**
- **Given** any helper is loading, **then** a skeleton shaped like its content shows, and AI helpers show what they're doing ("Finding recipes…").
- **Given** the helper's request fails, **then** I see a plain message and Retry; if a cached answer exists, it's shown instead.
- **Given** a 375 px-wide screen, **then** nothing scrolls sideways.
 
**HE-3 Regenerate (Should)**
- **Given** an AI suggestion, **when** I tap Regenerate, **then** a new answer replaces it and the old one is kept in history; I can regenerate at most 5 times per occurrence.
 
---
 
### GYM: Gym helper
 
**Why:** You said "Arms / Chest+Back" and wanted help deciding exercises, form videos inside the app, and set logging inside the task.
 
**Rules:** see [GYM: Gym helper](specs/helpers.md#gym-gym-helper) in `docs/specs/helpers.md`.
 
| ID | Story | Priority |
|---|---|---|
| GYM-1 | As a lifter, I want to pick today's muscle groups and get suggested exercises, so that I don't waste time deciding. | Must |
| GYM-2 | As a lifter, I want to watch a form video for an exercise without leaving the app, so that I do it correctly. | Must |
| GYM-3 | As a lifter, I want to log weight, reps and sets for each exercise inside the gym task, so that my workout is recorded with the quest. | Must |
| GYM-4 | As a lifter, I want my previous lifts (weight, reps, sets) saved and shown when I repeat a split, so that I know where to increase weight and can track my progress. | Must |
| GYM-5 | As a lifter, I want to swap a suggested exercise or add my own, so that the plan fits my gym. | Must |
| GYM-6 | As a lifter, I want a rest timer between sets, so that I keep a steady pace. | Should |
| GYM-7 | As a lifter, I want to see personal records and a simple progress chart per exercise, so that I can see I'm getting stronger. | Should |
| GYM-8 | As a lifter, I want to save a workout as a template ("Push A"), so that I can reuse it. | Could |
| GYM-9 | As a lifter who doesn't want stakes, I want the gym helper to work with the money stake turned off, so that I can still plan and log lifts. | Must |
| GYM-10 | As a lifter, I want a history of every workout and every exercise I've done, so that I can look back at my previous lifts anytime. | Should |
 
**Acceptance criteria**
 
**GYM-1 Suggestions**
- **Given** a gym occurrence with focus "Arms, Chest+Back", **when** I open the helper, **then** Arms, Chest and Back are pre-selected and I see 3 to 4 suggested exercises per group within 1 second.
- **Given** I've never done an Arms workout, **when** I pick Arms, **then** I see fresh rule-based suggestions (2 compound + 1 to 2 accessory).
- **Given** I set equipment to "Dumbbells only" in my profile, **then** no barbell or machine exercises are suggested.
- **Given** no muscle group is selected, **then** I see "Pick what you're training today" with the group chips.
 
**GYM-2 In-app video**
- **Given** an exercise with a video, **when** I tap its thumbnail, **then** the video plays inside the app (no new tab or YouTube app).
- **Given** a page with 6 exercises, **when** it loads, **then** no iframes load until one is tapped.
- **Given** an exercise without an embeddable video, **then** I see 3 to 5 written form cues instead.
 
**GYM-3 Log sets**
- **Given** Incline Dumbbell Press in today's workout, **when** I enter 50 lb × 10 and tap Add set, **then** set 1 appears immediately (optimistic) and is saved to this occurrence.
- **Given** a logged set, **when** I edit or delete it, **then** the change saves and totals update.
- **Given** I type letters or a negative number in weight or reps, **then** it's rejected inline; the weight field opens the decimal keypad on phones.
- **Given** I lose connection mid-workout, **when** I log sets, **then** they're queued and sync when I'm back online (Should).
- **Given** the occurrence is completed, **then** logged sets are still editable until settlement that night, then read-only.
 
**GYM-4 Previous lifts**
- **Given** I did Arms on Mon Jan 5 (Barbell Curl 70 lb × 12, 12, 12; Tricep Pushdown 50 lb × 10, 9, 8), **when** I pick Arms on Mon Jan 12, **then** the helper loads "Repeat your last Arms day (Mon Jan 5)" with both exercises, and each shows "Last: 70 lb × 12, 12, 12" above its inputs.
- **Given** last time I hit 12 reps on every set of Barbell Curl, **then** its hint says "Try 75 lb today."
- **Given** last time I got 10, 9, 8 on Tricep Pushdown, **then** its hint says "Stay at 50 lb, aim for one more rep."
- **Given** today's split is Chest + Back, **then** it loads my last Chest + Back workout, not my last Arms one. If I've never done that exact combination, each exercise still shows its own last numbers from any earlier workout.
- **Given** I tap "Suggest different exercises", **then** the repeated plan is replaced by fresh suggestions, and any exercise I've done before still shows its last numbers.
- **Given** I log today's sets, **when** I next pick Arms, **then** today's numbers are the ones shown as "Last".
- **Given** I'm on the set inputs, **then** the weight field is pre-filled with the hinted weight, so logging a set at that weight is one tap.
 
**GYM-9 Without pledges**
- **Given** the money stake is off, **when** I open a gym occurrence, **then** suggestions, videos, set logging and previous lifts all work, and no money is shown.
 
**GYM-10 Workout history (Should)**
- **Given** I open Profile → Workouts, **then** I see every workout newest first (date, split, exercises, total sets), and tapping an exercise shows all its past sets by date.
 
**GYM-5 Swap and add**
- **Given** a suggested exercise, **when** I tap Swap, **then** it's replaced by another exercise for the same muscle group and equipment.
- **Given** I search "cable fly" and pick it, **then** it's added to today's workout.
- **Given** my exercise isn't in the catalogue, **when** I create a custom exercise with a name and muscle group, **then** it's added and available next time (no video).
 
**GYM-6 Rest timer (Should)**
- **Given** I log a set, **then** a rest timer (default 90 s, adjustable) starts and vibrates/plays a sound at 0 if the device allows.
 
**GYM-7 PRs and progress (Should)**
- **Given** I log 55 lb × 8 when my previous best was 50 lb × 10, **then** I see a "New PR" badge (by estimated 1-rep max).
- **Given** 3+ sessions of an exercise, **then** a line chart shows estimated 1RM over time.
 
---
 
### JOB: Internship helper
 
**Why:** "Apply to 10 internships" is hard to start. The helper gives you where to look and counts your progress.
 
**Rules:** see [JOB: Internship helper](specs/helpers.md#job-internship-helper) in `docs/specs/helpers.md`.
 
| ID | Story | Priority |
|---|---|---|
| JOB-1 | As a job seeker, I want a list of good places to find internships, filtered by role type, so that I can start applying right away. | Must |
| JOB-2 | As a job seeker, I want to log each application in the task, so that my count goes up toward today's target. | Must |
| JOB-3 | As a job seeker, I want the quest to complete itself when I hit my target, so that I don't have to check in separately. | Must |
| JOB-4 | As a job seeker, I want to see all my applications and update their status over time, so that I can track my pipeline. | Should |
| JOB-5 | As a job seeker, I want a short checklist (resume tailored, referral asked, follow-up date), so that each application is solid. | Could |
 
**Acceptance criteria**
 
**JOB-1 Sources**
- **Given** an internships occurrence, **when** I open the helper, **then** I see at least 5 job sources as cards with name, description and an Open button (opens in a new tab, since job sites can't be embedded).
- **Given** I pick the "Data" filter, **then** only sources tagged Data or General show.
 
**JOB-2 Log applications**
- **Given** target 10 and 3 logged, **when** I add "Stripe · SWE Intern · https://…", **then** the counter shows 4 / 10 immediately.
- **Given** an invalid URL like `stripe`, **then** I see "Paste the job posting link."
- **Given** I already logged the same URL today, **then** I see "You already logged this one" and it isn't counted twice.
 
**JOB-3 Auto-complete**
- **Given** 9 of 10 logged, **when** I log the 10th, **then** the occurrence completes, the share is earned back, and I see a success state.
- **Given** I delete an application after completion, **then** the occurrence stays completed (no clawback) but the deletion is recorded.
 
**JOB-4 Pipeline (Should)**
- **Given** I open Applications from my profile, **then** I see every application grouped by status and can change status in one tap.
 
---
 
### COOK: Cooking helper
 
**Why:** "Cook at home / eat healthy" fails at "what do I make?" A 30-second quiz answers that.
 
**Rules:** see [COOK: Cooking helper](specs/helpers.md#cook-cooking-helper) in `docs/specs/helpers.md`.
 
| ID | Story | Priority |
|---|---|---|
| COOK-1 | As a home cook, I want to take a short quiz and get 3 recipe ideas, so that I can decide what to cook fast. | Must |
| COOK-2 | As a home cook, I want to skip the quiz and still see ideas, so that it never slows me down. | Must |
| COOK-3 | As a home cook, I want to pick a recipe and follow its steps on my phone, so that I can cook from the app. | Must |
| COOK-4 | As a home cook, I want to save recipes I liked, so that I can make them again. | Should |
| COOK-5 | As a home cook, I want a shopping list from a recipe's ingredients, so that I buy the right things. | Could |
 
**Acceptance criteria**
 
**COOK-1 Quiz**
- **Given** a cooking occurrence, **when** I answer "spicy, 30 min, chicken and rice", **then** within 8 seconds I see exactly 3 recipes that each take ≤ 30 minutes and use chicken or rice.
- **Given** my profile says vegetarian, **then** no recipe contains meat or fish (checked by an eval set).
- **Given** Claude returns malformed data or times out, **then** I see the 3 quick picks with "Couldn't get custom ideas, here are some favorites" and a Retry.
- **Given** I reopen the occurrence later, **then** the same 3 recipes load instantly from cache.
 
**COOK-2 Skip**
- **Given** I tap "Skip, just show me ideas", **then** 3 quick picks show without any AI call.
 
**COOK-3 Cook mode**
- **Given** I pick a recipe, **then** I see ingredients with checkboxes and numbered steps in large text, and the screen stays awake while cook mode is open (where the browser supports it).
- **Given** I finish, **when** I tap "I cooked it", **then** I'm taken to the meal photo check-in.
 
**COOK-4 Save (Should)**
- **Given** a recipe, **when** I tap Save, **then** it appears under Saved recipes in my profile and as a 4th option in future quizzes.
 
---
 
### AI: General AI helper
 
**Why:** Users will type quests we didn't plan for ("practice guitar", "read 20 pages"). They still deserve help.
 
**Rules:** see [AI: General AI helper](specs/helpers.md#ai-general-ai-helper) in `docs/specs/helpers.md`.
 
| ID | Story | Priority |
|---|---|---|
| AI-1 | As a user with an uncommon quest, I want an AI-made plan and checklist, so that I know how to do it today. | Must |
| AI-2 | As a user, I want the checklist to be tickable, so that I can follow it during the task. | Must |
| AI-3 | As a user, I want the AI to suggest a fitting verification method, so that my quest is as provable as possible. | Should |
 
**Acceptance criteria**
 
**AI-1 Plan**
- **Given** a general occurrence "practice guitar 30 min", **when** I open the helper, **then** within about 10 seconds I see a plan with 3 to 6 steps, a checklist, and up to 3 resource links.
- **Given** a link the model produced isn't reachable, **then** it isn't shown.
- **Given** I've hit 10 AI calls today, **then** I see "Daily AI limit reached, resets at midnight" and any cached plan still shows.
- **Given** a quest title that asks for something unsafe or not a habit, **then** the helper shows a polite generic message instead of a plan.
 
**AI-2 Checklist**
- **Given** a checklist, **when** I tick items, **then** they stay ticked after reload. Ticking all items doesn't complete the quest by itself (verification still applies).
 
**AI-3 Verification suggestion (Should)**
- **Given** I create "read 20 pages", **then** the AI suggests Focus timer, and I can accept or pick another method.
 
---
 
## Profile, reminders and calendar
 
### PRO: Profile and settings
 
| ID | Story | Priority |
|---|---|---|
| PRO-1 | As a user, I want a profile with my name, photo and overall stats, so that I see my progress at a glance. | Must |
| PRO-2 | As a user, I want to set timezone, units, first day of week, and helper preferences (gym equipment, dietary needs), so that the app fits me. | Must |
| PRO-3 | As a user, I want to manage connected accounts (Google Calendar, LeetCode username), so that integrations are in one place. | Should |
| PRO-4 | As a user, I want to change my email and password, so that my account stays secure. | Should |
| PRO-5 | As a user, I want to export my data and delete my account, so that I own my data. | Should |
| PRO-6 | As a user, I want to set dietary needs once, so that the cooking helper respects them. | Must |
 
**Acceptance criteria**
 
**PRO-1 Profile and stats**
- **Given** I open Profile, **then** I see display name, avatar (initials if none), member since, overall completion % (last 30 days), current and best streak, total earned back and total forfeited (if the money stake is on), unlimited screen-time days this month (if the screen-time stake is on), freeze days left, appeals left, and emergency unlock history.
- **Given** I upload an avatar over 5 MB or not an image, **then** it's rejected with a clear message.
 
**PRO-2 Preferences**
- **Given** I change units from lb to kg, **then** every weight in the app (including past sets) is shown in kg, converted from stored values, rounded to 0.5.
- **Given** I change timezone, **then** only future occurrences use the new timezone; past ones keep their dates.
 
**PRO-3 Connected accounts (Should)**
- **Given** I enter a LeetCode username that doesn't exist, **then** I see "We couldn't find that LeetCode user."
 
**PRO-4 Email and password (Should)**
- **Given** I change my password, **then** I must enter the current one, and all other sessions are logged out.
 
**PRO-5 Export and delete (Should)**
- **Given** I tap Export, **then** I download a JSON file with my quests, occurrences, ledger, workouts and applications.
- **Given** I tap Delete account and type my password to confirm, **then** my account, photos and data are deleted within 24 hours and I'm logged out. My password is asked for again. An active pledge has to end first, by itself or by an emergency unlock, or deleting would be a free way out.
 
**PRO-6 Dietary needs**
- **Given** I set "vegetarian, no peanuts", **then** the cooking quiz pre-fills it and recipes respect it.
 
---
 
### NOTIF: Reminders and data retention
 
| ID | Story | Priority |
|---|---|---|
| NOTIF-1 | As a user, I want an evening reminder when quests or makeups are still open, so that I don't miss them by forgetting. | Stretch |
| NOTIF-2 | As a user, I want a morning notice of today's screen-time limit, so that I set it before I start scrolling. | Stretch |
| NOTIF-3 | As a user, I want my check-in photos deleted after 30 days, so that my photos don't pile up on a server. | Must |
 
**Acceptance criteria**
- **NOTIF-1:** **Given** reminders are on and I have open quests at 20:00 my time (time adjustable), **then** I get one web push: "2 quests and 1 makeup left today." **Given** everything is done, **then** no push is sent.
- **NOTIF-1:** **Given** iOS, **then** push works only once the PWA is installed to the home screen (iOS 16.4+), and Settings says so.
- **NOTIF-2:** **Given** a limit today, **then** a push at 08:00 says "Entertainment limit today: 60 min."
- **NOTIF-3:** **Given** a verification photo older than 30 days, **when** the nightly cleanup runs, **then** the file is deleted from storage and the row keeps only the result. Calibration photos are kept until the quest is deleted.
 
---
 
### CAL: Calendar import
 
| ID | Story | Priority |
|---|---|---|
| CAL-1 | As a user, I want to connect Google Calendar (read-only), so that recurring events can become quests. | Should |
| CAL-2 | As an Apple Calendar user, I want to paste my calendar's shareable ICS link, so that I get the same import. | Should |
| CAL-3 | As a user, I want the app to suggest which events should be quests, so that I don't add them one by one. | Could |
 
**Acceptance criteria**
- **Given** I connect Google with read-only scope, **when** import runs, **then** I see my recurring events for the next 2 weeks with an "Add as quest" button each; nothing is created without my tap.
- **Given** an event I already turned into a quest, **then** it shows "Added" and can't be added twice.
- **Given** an invalid ICS link, **then** I see "We couldn't read that calendar link."
- **Given** I disconnect Google, **then** stored tokens are deleted and existing quests remain.
- OAuth refresh tokens are stored encrypted.
 
---
 
## Stretch: customization and groups
 
### THEME: UI customization presets
 
**Why:** Personalization makes the app feel like yours. Presets (not a free-form editor) keep it polished and accessible.
 
**Rules**
- Presets are sets of design tokens (CSS variables): background, surface, text, accent, success, danger, radius, font. Built with Tailwind + CSS variables so a preset swaps without reloading.
- v1 stretch ships 5 presets: **Default**, **Midnight**, **Forest**, **Sunset**, **High Contrast**. Each has light and dark variants.
- Every preset must pass WCAG AA contrast (4.5:1 for body text). High Contrast passes AAA.
- Saved to the user's account, so it follows them across devices.
 
| ID | Story | Priority |
|---|---|---|
| THEME-1 | As a user, I want to pick a theme preset, so that the app looks the way I like. | Stretch |
| THEME-2 | As a user, I want light, dark or follow-my-device mode, so that it's comfortable at night. | Stretch (Should if time) |
| THEME-3 | As a user, I want to preview a preset before applying it, so that I don't have to guess. | Stretch |
| THEME-4 | As a user, I want to choose compact or comfortable density, so that I see more or tap more easily. | Stretch (Could) |
| THEME-5 | As a user, I want to reorder the cards on Today, so that my most important quests are on top. | Stretch (Could) |
 
**Acceptance criteria**
- **Given** I'm in Settings → Appearance, **when** I tap "Forest", **then** the whole app switches to Forest instantly, without a page reload.
- **Given** I chose Forest on my laptop, **when** I open the app on my phone, **then** it's Forest there too.
- **Given** mode "System" and my phone switches to dark mode, **then** the app switches to the preset's dark variant.
- **Given** I tap a preset thumbnail, **then** a preview of the Today screen shows in that preset with Apply and Cancel.
- **Given** any preset, **when** automated contrast checks run in CI, **then** all text/background pairs pass AA.
- **Given** the app loads, **then** the saved theme is applied before first paint (no flash of the default theme).
 
---
 
### GRP: Groups and leaderboards
 
**Why:** Friends keep each other honest. Competition is opt-in and privacy-first.
 
**Rules**
- A group has a name, an owner, up to 20 members, and an invite code/link that the owner can reset.
- The leaderboard ranks by **completion % this week** (Mon–Sun in each member's timezone), tie-broken by current streak. Built with SQL window functions (`RANK() OVER …`).
- **Privacy defaults:** money amounts are never shown to a group. Quest titles are hidden unless the member opts in (otherwise "3 quests"). Lift numbers are shared only if the member turns on "Share lifts with this group."
- Leaving a group removes the member's data from its leaderboard immediately.
 
| ID | Story | Priority |
|---|---|---|
| GRP-1 | As a user, I want to create a group and invite friends with a link, so that we can keep each other accountable. | Stretch |
| GRP-2 | As a friend, I want to join a group with an invite link, so that I can compete. | Stretch |
| GRP-3 | As a member, I want a weekly leaderboard by completion %, so that I see who's most consistent. | Stretch |
| GRP-4 | As a competitive lifter, I want to opt in to sharing my best lifts, so that friends can compare bench, squat, deadlift and curl. | Stretch |
| GRP-5 | As a member, I want to control what the group sees, so that my private habits stay private. | Stretch |
| GRP-6 | As a member, I want to leave a group, and as an owner, remove a member, so that groups stay healthy. | Stretch |
 
**Acceptance criteria**
- **Given** I create "Study Squad", **then** I'm its owner and get an invite link.
- **Given** a valid invite link, **when** a logged-in friend opens it and taps Join, **then** they're a member; if logged out, they sign up/log in first and then join.
- **Given** an invite code the owner reset, **when** someone uses the old link, **then** they see "This invite has expired."
- **Given** a group with 20 members, **when** someone tries to join, **then** they see "This group is full."
- **Given** members with 90%, 75% and 75% completion and streaks 5 and 2 for the tied pair, **then** the board shows 1st, 2nd (streak 5), 3rd.
- **Given** a member hasn't opted in to sharing lifts, **then** the Lifts tab shows "Private" for them, never their numbers.
- **Given** any group view, **then** no pledge or ledger amount appears anywhere (covered by an API test that checks the response body).
- **Given** I'm not a member of a group, **when** I request its leaderboard via the API, **then** I get 404.
- **Given** I leave a group, **then** I disappear from its leaderboard on the next load.