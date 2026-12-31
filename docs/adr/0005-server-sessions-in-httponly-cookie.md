# 0005: Server-side sessions in an httpOnly cookie

## Status
Accepted, Dec 29, 2026

## Context
QuestBank is a PWA that people keep open on their phones for weeks (AUTH-4:
30-day sliding sessions). Log out must really end the session (AUTH-3). Accounts
hold money, so a stolen login is costly.

## Options
1. JWT in localStorage
2. JWT in an httpOnly cookie
3. Random session token in an httpOnly cookie; its SHA-256 hash in a sessions table

## Decision
Option 3.

- localStorage is readable by any script on the page, so one XSS bug leaks every
  session. An httpOnly cookie can't be read by JavaScript at all.
- A JWT stays valid until it expires, so log out and "sliding" both need a
  server-side list anyway. A session row can be deleted (log out) or extended
  (sliding) directly.
- Only the token's hash is stored, so a leaked sessions table logs nobody in.

Cookie flags: HttpOnly, Secure, SameSite=Lax, Max-Age 30 days.

## Consequences
- One indexed database read per authenticated request. Fine at our scale.
- CSRF: SameSite=Lax blocks cross-site POSTs; GET requests never change data.
- CORS (Day 14): allow_credentials=True with the exact web origin, never "*".
- Tests use an https:// base URL so the Secure cookie is sent.