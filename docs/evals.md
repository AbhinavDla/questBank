# Evals: how good is the photo check?

An eval is a test for something that isn't exact. The cases are in
`apps/api/evals/cases.toml`, the pictures in `apps/api/evals/photos` (never committed).
Run it from `apps/api` with your own key in `.env`. It costs about a cent per case:

```
uv run python -m evals.photo_eval
```

**Goal:** no cheat accepted among the obvious cases, and at least 95% of the honest
photos accepted. Refusing somebody who really went is the worse mistake.

**Rules:** change one thing at a time. Run every version three times. Keep a few cases
aside that you don't look at while you change the prompt. Every appeal is a candidate
for a new case, if the user agrees.

| Date | Prompt | Model | Precision | Recall | Cost | What we learned |
| --- | --- | --- | --- | --- | --- | --- |
| not run yet | v1 | claude-sonnet-5-6 | | | | |
