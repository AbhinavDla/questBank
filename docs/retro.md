# Looking back

The first part is from the code and the commits. The second part only you can answer: write it in
your own words, because an interviewer will ask for exactly this.

## What the tests and the tools found

Each of these looked fine when it was written.

| Found by | What was wrong | What changed |
| --- | --- | --- |
| The first load test (Day 24) | The API stopped at 0% CPU. Threads waited for connections, and connections for threads | Wait for a turn before taking a thread |
| A real query plan (Day 25) | The new index hardly helped, because each user has their own midnight | A second condition that is true everywhere on earth |
| A test that searches every table (Day 40) | A deleted task's title lived on in the ledger, which can never be changed | The ledger stores amounts and IDs. Titles are read from the quest |
| Writing the bucket's rule down (Day 41) | After 30 days it would have deleted the photo of your gym, and then no photo could ever match | Two folders: checks expire, places don't |
| `pip-audit` (Day 40) | A hole in Pillow without a fix | Checked that we never call that part, and wrote down when to look again |

The pattern: four of the five were found by *looking at the whole*, not by testing one function.

## What we left out, and why

After Day 42, seven more days closed most of this list: accounts, Google, reminders, themes,
stronger proof, helper extras, and the profile. What is left:

| Left out | Why | What it would take |
| --- | --- | --- |
| A phone app that blocks other apps | Impossible on the web | A second project |
| Videos for 23 of the exercises | Somebody has to watch a video before the app shows it. Until then, the cues are text | An hour |

## For you

- Three things that went well:
- Three that didn't:
- Which day took much longer than planned? What would you ask yourself next time before you start it?
- Sprint 2 was planned with 45 points, after a sprint of 10. What do you plan with now?
- Which part would you be embarrassed to show? What is its first fix?
- What comes next, and which [ADR](adr) does it need?
