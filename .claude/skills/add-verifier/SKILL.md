---
name: add-verifier
description: Use when adding a new way to prove a task in QuestBank, such as steps or sleep.
---

Read `CLAUDE.md` first: the owner writes feature code unless they ask you to.

1. Read `apps/api/questbank/verification/domain.py`, and LeetCode as the example:
   `leetcode.py` (the adapter), `leetcode_check.py` (the use) and their tests.
2. Write the tests first: accepted, rejected with a reason, evidence missing, the other
   service down, 401, and somebody else's task (404).
3. Put an outside service behind its own `Protocol`, in one file.
4. Add the method to `VerificationMethod`, its verifier to `verifiers` in `domain.py`,
   and its unit in `quests/makeups.py` if it can be counted.
5. An outage becomes `pending_review` and is tried again. It never costs the user money.
6. Don't touch the ledger: completing a task already pays.
7. In `apps/api`, run `uv run pytest tests/verification tests/quests`, ruff and mypy.
   Then add the route to `docs/api.md` and a line to `CHANGELOG.md`.
