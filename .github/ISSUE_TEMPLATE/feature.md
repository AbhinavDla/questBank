---
name: Feature
about: One small piece of a user story
labels: feat
---
**Story:** QU-1 in docs/stories.md
**What:** Add POST /quests that creates a quest for the logged-in user.
**Acceptance criteria**
- [ ] 201 with the quest JSON on valid input
- [ ] 422 when days_of_week is empty
- [ ] 401 when not logged in
**Size:** S (under 90 minutes) or M (one session)