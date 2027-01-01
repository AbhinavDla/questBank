# Personas
 
Who QuestBank is for. Each persona's scenarios are end-to-end checks across several features; the per-feature criteria live in [stories.md](stories.md). David, Sam, Alex and Priya each have one as a browser test in `apps/web/e2e`.
 
## 1. David, the committed builder (primary)
CS student juggling LeetCode, internship applications, lifting and cooking. **Money stake**, $70 over 2 weeks.
*Covers:* PL, QU, VE, ST, GYM, JOB
 
- **Given** David locks a $70 pledge on 4 quests, **when** he opens Today, **then** he sees only today's quests with their shares, and the ledger sums to zero.
- **Given** he did Arms last Monday at 70 lb × 12, 12, 12, **when** he picks Arms this Monday, **then** last week's exercises load with "Try 75 lb", and a live gym photo check-in earns back the share.
- **Given** he logged 6 of 10 applications on Tuesday, **when** Wednesday loads, **then** a makeup asks for 10 more, and finishing it refunds Tuesday's share.
- **Given** an active pledge, **when** he tries to lower a target from 10 to 3, **then** it's refused until the pledge ends.
 
## 2. Maya, the custom-habit user
Grad student whose habits fit no template: "Write 300 words of my thesis", "Read 20 pages", "No phone after 11 pm". **Money stake.**
*Covers:* QU (any title), AI, HE, VE (timer, honor), PL (weights)
 
- **Given** Maya types "Write 300 words of my thesis", **then** it saves as General, and the AI suggests a focus timer check-in.
- **Given** today's note says "methods section", **when** she opens the helper, **then** she gets a short plan, a checklist and real links within about 10 s, and it's cached for next time.
- **Given** "No phone after 11 pm" is an honor quest, **when** she adds it to a pledge, **then** she must acknowledge it's on the honor system.
 
## 3. Sam, the stakes-shy friend
Won't put money in; wants to study more and scroll less. **Screen-time stake only.**
*Covers:* SCR, ST, PL-8
 
- **Given** a screen-time-only pledge, **then** no money appears anywhere, and Sam sees which app categories are limited and which never are.
- **Given** Monday was 50% done, **when** Tuesday starts, **then** he sees a 60-min limit with Screen Time setup steps.
- **Given** that limit, **when** he finishes Tuesday's quests and Monday's makeup, **then** the limit lifts right away.
- **Given** Wednesday was 0% done, **then** Thursday's limit is 30 min, never lower.
 
## 4. Alex, the first-time habit builder
First year living alone, orders takeout most nights, has never kept a habit. **Practice week, then a small money stake.**
*Covers:* AUTH (sign-up, onboarding), FAIR (practice week), COOK, ST (rollover)
 
- **Given** Alex just signed up, **then** Today shows "Practice week · day 1 of 7" and no pledge can be locked yet.
- **Given** the quiz answers "comfort, 30 min, eggs and pasta" and a vegetarian profile, **then** 3 vegetarian recipes of 30 min or less appear.
- **Given** Alex's first pledge closed with $4 forfeited, **when** a new pledge starts 3 days later, **then** it includes the $4 rollover.
 
## 5. Omar, the privacy-careful traveler
Security engineer who flies for work. Signs in with Google and expects his data to be handled carefully. **Money stake.**
*Covers:* AUTH (Google, reset, rate limits), PRO, NOTIF-3, FAIR (freeze, appeals), time zones
 
- **Given** 5 wrong passwords in 15 minutes, **then** the 6th try is blocked and the message never reveals whether the email exists.
- **Given** he moves from Chicago to Los Angeles time, **then** past occurrences keep their dates, and settlement runs at 3 am local time.
- **Given** a flight day, **when** he freezes it the night before, **then** that day has no stakes, makeups or limits.
- **Given** the AI rejects his photo but GPS and the code passed, **when** he appeals, **then** it's accepted at Medium tier and he has 2 appeals left.
- **Given** he exports, then deletes his account, **then** he gets a JSON file with all his data, and his account and photos are deleted within 24 hours.
 
## 6. Nina, the calendar planner
Junior PM whose week is already in Google Calendar; forgets things unless reminded. **Money stake.**
*Covers:* CAL, NOTIF (reminders), QU-7
 
- **Given** a read-only Google connection, **then** she sees her recurring events with "Add as quest", and nothing is created until she taps.
- **Given** the AI suggests events to turn into quests, **then** recurring habits are suggested and one-off meetings aren't.
- **Given** a quest still open at 8 pm, **then** she gets one push reminder, and none on days when everything is done.
 
## 7. Priya, the competitive friend (stretch)
Studies harder when friends can see; private about money. **Screen-time stake**, in the "Study Squad" group.
*Covers:* GRP, THEME
 
- **Given** an invite link, **when** Priya opens it logged out, **then** she signs up and lands in the group.
- **Given** she's at 90% and David at 75% this week, **then** she ranks above him and no money appears anywhere in the group.
- **Given** she picks the Midnight theme on her laptop, **then** her phone shows Midnight too, with no flash of the default theme.
 
## Coverage
 
| Epic | Personas | Epic | Personas |
|---|---|---|---|
| AUTH | Alex, Omar | HE, AI | Maya |
| QU | David, Maya, Nina | GYM, JOB | David |
| PL | David, Maya, Sam | COOK | Alex |
| SCR | Sam | PRO | Omar |
| ST | David, Sam, Alex | NOTIF | Nina, Omar |
| FAIR | Alex, Omar | CAL | Nina |
| VE | David, Maya, Omar | THEME, GRP | Priya |
 