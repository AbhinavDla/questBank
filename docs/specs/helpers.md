# Helpers

Opening a task opens its helper. One question, `GET /occurrences/{id}/helper`, and the server decides which helper answers. The answer's `kind` tells the web app which screen to show.

## HE: Task helpers (framework)

- `HelperRegistry` maps a task type to an object with `view(user, occurrence)`. A type without one gets the general helper. A new helper is a class and one `register` line.
- Every helper works without AI. `AI_ENABLED=false` is the normal state on a laptop.
- AI answers are kept in `helper_suggestions`, per task and per question. Opening a task again never asks Claude again. "Other ideas" adds an answer, five times at most.
- 10 questions to Claude per person and day, over all helpers. Answers that are already there don't count.
- Titles, notes and search results are data. Every prompt says so, and no answer can move money.

## GYM: Gym helper

- **Muscles:** read from today's note, then from the title. Without any, the person picks.
- **Exercises:** the last workout with exactly these muscles, or the main lifts first from a catalogue of 37 written for QuestBank. At most 8 when a makeup is merged in. Only equipment from the profile, and bodyweight.
- **Target:** every set at 12 reps means more weight (5 lb or 2.5 kg, double for legs) and 8 reps. Otherwise the same weight, and one more rep than your worst set.
- **Estimated one-rep max:** `weight x (1 + reps / 30)`. A single rep is its own maximum.
- **Forgiven:** a missed workout is forgiven when all its muscles were trained in the last 48 hours.
- **Sets** can be changed until 3 a.m. Weights are stored in kilograms and shown in the person's unit.

## JOB: Internship helper

- 8 places to look, as a list in the code. No scraping.
- A link is cleaned before it's compared: lower-case host, no `utm_` and similar parameters, no fragment.
- The same link counts once a day. At the target, the task completes by itself. With a makeup, the target counts twice.
- Deleting a line takes nothing back, and the row stays in the database with `deleted_at`.

## COOK: Cooking helper

- Quiz: craving, time, fridge. The diet comes from the profile.
- Our code checks the time and the diet again, with a list of words. It's strict on purpose, and with a nut allergy no phrase counts as harmless.
- If Claude doesn't answer, or nothing passes the check, 3 of 6 built-in recipes are shown.
- Proof: a photo of the meal with a fresh code. No place, because a meal can be cooked anywhere.

## AI: General AI helper

- First a web search, then a plan that refers to results by number. The model never writes an address, so it can't invent one.
- A failed search gives a plan without links. A failed plan gives an error, and the tips stay.
- The plan may suggest a better proof. The person decides.
- Ticking every step completes nothing.

## Coach

`POST /me/coach` is the only agent: Claude may call two tools, which read this person's workouts, for at most 6 rounds. The person's ID is inside the tool, never a parameter.
