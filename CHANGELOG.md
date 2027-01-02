# Changelog

What changed in each release, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com), and the numbers follow
[Semantic Versioning](https://semver.org). "Day" means the day of the plan in
[docs/roadmap.md](docs/roadmap.md). None is tagged yet: put in the real date when you tag it.

## [Unreleased]

### Added

- Photo check-in: a code, a live photo at your place, and a check by Claude
- If the check is down, it keeps trying for an hour. Then the photo counts
- Screen time as a stake, with money or without
- Import from a calendar link or file, with suggestions
- Emergency unlock: a reason, a sentence, a day of waiting, and a 10% fee that goes to your next pledge
- Forfeited money joins your next pledge
- Two freeze days a month, a practice week without stakes, and three appeals a month
- A gym helper: exercises for today's muscles, last time's numbers, a target, a rest timer, and records
- An internships helper: where to look, and a log that completes the task at your target
- A cooking helper: three recipes for your time, your fridge and your diet, and a photo of the meal as proof
- A plan with real links for any other task, and a coach that answers from your own lifts
- Ask Claude Code what is due today, through a small MCP server in `tools/mcp`
- Download everything we know about you, or delete your account
- Groups with an invite link, a weekly leaderboard, best lifts, and a feed. Everything about you is off until you turn it on
- LeetCode tasks are proven by what you solved, with or without a tap
- Every try, with the reason when it didn't count
- Forgotten password, a new email or password, and a short welcome
- Sign in with Google, and suggestions from Google Calendar
- Two reminders a day on your phone: what is due, and what is still open
- Five themes, light or dark, a compact view, your own order on Today, and a week view
- A timer that notices when you leave, and asks for two photos in a long session
- Moving your gym: the new place counts from the next day
- Saved workouts, sets that wait for the network, form videos, a shopping list, and a checklist for applications
- A profile photo, your numbers in one place, screen-time history, and a summary when a pledge ends
- A worker for slow work, a cache, rate limits, and health checks

### Security

- The ledger no longer repeats the titles of your tasks, so deleting them really deletes them
- Photos of your place are kept while the quest lives. Only photo checks expire after 30 days
- Photos lose their metadata, have private links, and are deleted after 30 days

## [0.3.0] - Day 23

The whole promise: what happens when you miss a day, and what your days add up to.

### Added

- Each night at 03:00 your time, missed tasks are found and their money goes on hold
- One day to make up for it. Done: the money is back. Not done: it waits for your next pledge
- A makeup joins the same task of the next day, or gets a card of its own
- Pledges close by themselves, and the money you earned returns to your wallet
- Progress: streaks, completion, your week, and where your money is
- A production image, a deploy workflow (off until AWS is set up), and a runbook
- Demo data with three weeks of history: `python -m questbank.seed`

### Security

- Security headers on every answer, and writes only from our own site

## [0.2.0] - Day 20

The money demo: put an amount at stake, and earn it back task by task.

### Added

- A wallet, and a ledger in which every movement has two sides and adds up to zero
- Pledges over 7 to 60 days, with a preview of what each task is worth
- Weights, so a hard habit can carry more money
- A share that returns the moment a task is done, and a history of every cent
- A browser test that plays the whole story

### Security

- The database refuses any change to ledger rows
- The same request sent twice moves money once
- While money is on a quest, its days, proof and target can't be made easier

## [0.1.0] - Day 16

The first slice: sign up, plan your days, and check in from your phone.

### Added

- Accounts with email and password, and a profile with preferences
- Quests on chosen weekdays, with a type guessed from the title
- Today, in the user's own time zone, with progress
- Check-in by honor and by timer, with every attempt on record
- A web app that installs on a phone

### Security

- Five failed logins for one email block it for 15 minutes
- Errors never show internals, only a request ID
- CI checks every dependency for known holes
