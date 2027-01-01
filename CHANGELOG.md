# Changelog

What changed in each release, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com), and the numbers follow
[Semantic Versioning](https://semver.org).

## [0.2.0] - 2027-01-11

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

## [0.1.0] - 2027-01-07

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
