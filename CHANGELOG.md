# Changelog

What changed in each release, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com), and the numbers follow
[Semantic Versioning](https://semver.org).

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
