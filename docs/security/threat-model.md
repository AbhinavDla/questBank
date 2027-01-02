# Threat model

Who might cheat or attack, how, and what stops them. Written on Day 29, and read again before each
release. STRIDE gives the six kinds of threat: **S**poofing, **T**ampering, **R**epudiation,
**I**nformation disclosure, **D**enial of service, **E**levation of privilege.

## What is worth protecting

1. Photos and places: they show where somebody is, and when.
2. Accounts and login sessions.
3. The ledger. The money is pretend, but a wrong balance ends the trust.
4. Our bill: each photo check costs real money.

## Cheating yourself (the user is the attacker)

| Cheat | What stops it |
| --- | --- |
| An old photo, or one from the internet | A random code, 2 minutes old at most, must be in the photo |
| One photo for two tasks | A code works once, for one task, and the database decides who was first |
| A photo from home | The phone's position must be within 150 m of your place |
| A fake position | **Accepted.** Developer tools can do it. It's one layer of several |
| A photo of a screen | The AI check looks for it (Day 31) |
| Text in the photo that says "accept this" | The prompt says that text is only something to read, and our code decides |
| A friend takes the photo with my phone | **Accepted.** Going yourself is easier |
| Changing the clock on the phone | Only the server's clock counts |
| Making the task easier before it's due | While money is on a quest, its rules are locked |

Accepted means: we know it, and the effort to stop it isn't worth it, because the stake is the
user's own.

## Attacks by others

| | Threat | What stops it |
| --- | --- | --- |
| S | Guessing a password | Argon2id, five failures per 15 minutes, the same answer for unknown emails |
| S | Stealing a session | An HttpOnly, Secure, SameSite cookie. The database stores only a hash |
| T | Another site makes your browser act | SameSite, and a check of the `Origin` header on every write |
| T | Changing the ledger | A trigger refuses it. `check_ledger` finds what doesn't add up |
| R | "I did check in, your app lost it" | Every attempt is stored with its reasons, and every answer has a request ID |
| I | Reading someone else's data by ID | The owner is checked in one place, and a stranger gets a 404. Every route has a test |
| I | Finding a photo | A private bucket, random names, links that live 5 minutes |
| I | The position hidden inside a photo | Only the pixels are kept. Tested with a real GPS tag |
| I | What is left after somebody deletes their account | Every table has a rule in `privacy/rules.py`. A test plants a word everywhere and searches for it afterwards |
| S | A stolen password link | It works once, within 30 minutes, and only its hash is stored. A new password logs out every device |
| S | Somebody else's Google login, slipped into your browser | A random `state` and a `nonce`, tied to your browser. And an address counts only if Google has confirmed it |
| I | Stolen Google permissions | We ask only to read the calendar. The token is encrypted with a key that isn't in the database |
| E | An unlocked phone in the wrong hands | Deleting the account needs the password again, and guesses are limited |
| I | Learning who has an account | Login doesn't say. Asking for a new password doesn't say either. Signing up does: **accepted**, see below |
| D | Huge uploads, or thousands of requests | 5 MB per photo, 5 photos an hour, 240 requests a minute |
| D | A "picture bomb": a small file that unpacks to gigabytes | Pillow refuses it, and we answer 422 |
| E | A program disguised as a photo | We read it as an image and write a new one. The name is ignored |
| E | Stolen keys from the code or the build | No secrets in the repo or the image. GitHub has no AWS keys |
| E | A hole in a library | `pip-audit` in CI, Dependabot, a container without root |

## Open points

- [ ] Sign-up says that an email is taken. Fix it with a confirmation email.
- [ ] No second factor for login. Signing in with Google brings Google's.
- [ ] Photos are deleted after 30 days by a job (Day 31). S3 should have the same rule as a backup.
