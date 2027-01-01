# Spec: stakes, settlement, makeups and rollover

The business rules behind the [pledges](../stories.md), [screen-time](../stories.md) and [settlement](../stories.md) stories. Stories say *what users can do*; this file says *exactly how the rules work*, so the code and tests have one source of truth. Read it before building the ledger and settlement.

## PL: Pledges and the ledger

- All money is stored as **integer cents**. Never floats.
- The ledger is **append-only** and **double-entry**: every movement is one transaction with entries that sum to 0. Nothing is ever updated or deleted; corrections are new reversing entries.
- Accounts per user: `wallet` (money the user has said is available), `locked` (pledged and waiting), `at_risk` (missed, waiting one day for its makeup), `earned_back`, `forfeited`, `rollover_pending` (forfeited money waiting for the next pledge). There is no "lost" account: forfeited money always gets another chance.
- A pledge has: start date, end date (7 to 60 days), linked quests, stakes (money amount and/or screen time), payout policy, rollover amount, status (`active`, `closing` (waiting on the last makeups), `completed`, `unlocked_early`). This epic covers the **money** stake; screen time is in SCR.
- **Payout policy (Strategy pattern):** v1 ships **Equal split**: share = amount ÷ number of scheduled occurrences in the period. Remainder cents go to the last occurrence so the shares add up exactly. **Weighted** (user sets weights per quest) is Should.
- **One active pledge at a time.** It can cover several quests.
- A pledge can't be edited after it's locked. It can only be settled or unlocked early (see ST).
- Stakes are optional: users with no stakes still get quests and helpers.
- Money flow for one share: `locked → earned_back` on completion; `locked → at_risk` when missed; then `at_risk → earned_back` if the makeup is done, or `at_risk → forfeited` if not (see ST).

---

## SCR: Screen-time stake

- A pledge can use the **money stake**, the **screen-time stake**, or **both** . They work in different ways on purpose. Money must move exactly once, so the ledger listens to events. A screen-time limit is only an answer about yesterday, so it is worked out when somebody asks, and never stored.
- **Only entertainment apps are limited:** social, video, games. **Never** calls, messages, maps, school, health or banking apps. The user sees this list when turning the stake on.
- **The limit for tomorrow comes from today's day completion:**

| Today's completion | Tomorrow's entertainment limit |
|---|---|
| 100% (or nothing was due, or a freeze day) | Unlimited |
| 50% to 99% | **60 minutes** |
| Under 50% | **30 minutes** |
| Hardcore mode (opt-in), under 50% | **15 minutes** |

- **The floor is 30 minutes** (15 in opt-in hardcore mode). The limit never goes lower, so the consequence hurts without cutting someone off completely.
- **Getting unlimited back (decided: right away):** the limit lifts the moment the user finishes **all of the limited day's quests plus yesterday's makeups**. If they don't, the next day's limit is computed from that day's completion as usual.
- **v1 is honor mode.** QuestBank can't block apps from a web app. Each morning it shows the limit and step-by-step instructions to set it in **iOS Screen Time** (App Limits → Entertainment, Social, Games) or **Android Digital Wellbeing**, and the user ticks "I set it." When the limit lifts, it tells them to remove it.
- **Built for enforcement later.** `GET /me/screen-time-policy` returns `{date, limit_minutes, categories, lifts_when, lifted_at}`. A native companion app (Swift with Family Controls on iOS, Kotlin on Android) can read this and enforce it in v2 without changing the backend.
- Only "I set it" is stored (`screen_time_confirmations`). The limits of past days are worked out from the tasks.

---

## ST: Settlement, makeups, catch-up refunds and rollover

- **Settlement runs nightly at 03:00 in each user's timezone** (APScheduler job, idempotent). For day D it:
  1. Marks every still-pending occurrence of D as `missed`.
  2. For each missed occurrence that isn't itself a makeup and isn't frozen or excused: creates a **makeup** due on D+1, merged by the quest's helper (`merge_makeup()`), and moves its share `locked → at_risk`.
  3. For each makeup that was due on D and isn't done: marks it `failed` and moves its share `at_risk → forfeited`.
  4. Computes day D's completion and sets D+1's screen-time limit (see SCR).
- **A makeup carries over one day only.** A makeup that's missed doesn't get its own makeup.
- **Completing a makeup** moves its share `at_risk → earned_back` straight away (the catch-up refund). Example: 80% on Monday, then 100% of Tuesday plus Monday's makeups, refunds exactly what 100% on both days would have.
- **How makeups merge** (each helper decides, so it stays safe and sensible):

| Task kind | Rule | Example |
|---|---|---|
| **Countable** (internships, LeetCode problems, pages) | Add the counts, capped at **2× the normal target** | Mon 10 missed + Tue 10 = **20** on Tue |
| **Once a day** (cook at home, meditate, call grandma, most honor tasks) | Doesn't stack. Doing today's task also completes the makeup | Cook once on Tue covers Mon's makeup too |
| **Gym, different splits** | Combine the splits, capped at about **8 exercises** total | Mon Chest+Back missed + Tue Arms = **Arms + Chest + Back** on Tue |
| **Gym, same split** | Doesn't double. Doing it once covers both | Mon Arms missed + Tue Arms = **Arms once** |
| **Gym, recently trained muscle** | A muscle trained in the last 48 hours is **forgiven** (dropped from the makeup, share refunded) | Chest done Sun, Chest missed Mon → forgiven |
| **Timed** (focus timer) | Add the minutes, capped at 2× | 30 + 30 = 60 min |
| **No occurrence of that quest tomorrow** | The makeup is its own card on tomorrow's Today | Missed Mon "Read 20 pages", no reading Tue → "Makeup: Read 20 pages" card |

- **End of a pledge:** the pledge goes to `closing` after its last day, waits for the last makeups to settle, then closes. On close, `earned_back` moves to the wallet.
- **Rollover:** on close, the pledge's forfeited money moves `forfeited → rollover_pending`. When the user locks their next pledge with a money stake, the whole `rollover_pending` balance is added to it (`rollover_pending → locked`) and spread across its shares. There's no deadline: until then it stays in `rollover_pending`.
- **Rollover always happens.** There's no limit on how many times money can roll. If rolled-over money is forfeited again, it rolls into the pledge after that. The unlock fee is forfeited money too, so it also rolls over.
- **Rolled-over money never goes straight back to the wallet.** It can't be withdrawn or skipped when locking the next money pledge. The only ways out of a pledge are completing tasks or an emergency unlock, so the cost of missing is that the money stays locked away for longer.

---

## FAIR: Fairness and safety valves

- **Freeze days:** 2 per calendar month. Declared **ahead of time** (by 23:59 the day before). A frozen day has no stakes: no shares at risk, no makeups, no screen-time limit, and it's left out of completion %. Unused freezes don't carry over.
- **Practice week:** a new user's first 7 days. Quests, helpers and check-ins all work, and the app shows what *would* have happened ("You'd have earned $8.00 and had a 60-min limit Tuesday"), but no stakes apply. Users can end it early to start a pledge.
- **Appeals:** when an AI check rejects a photo but the GPS and code checks passed, the user can appeal. The check-in is then accepted at Medium tier and flagged. **3 appeals per calendar month.** Every appeal is saved for the eval set.
- **Targets locked:** during an active pledge, a quest's schedule can't change and its target can't go down (see QU-5).
