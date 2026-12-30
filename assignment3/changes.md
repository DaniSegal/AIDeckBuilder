# Changes made by people

**No slide was ever edited by hand.** Each time something was wrong, we changed the Skill, the brief, the
source notes or the code, and ran the agent again. The final deck is the file the agent built.

The code, the tests and the Skill were written with the help of Claude Code.

## Prepared by hand, as the assignment allows

Slide templates and colors, the outline format, the brief, the sources and source notes, the Skill, and the
checks.

## What each run taught us

| Run | Model | Result | Calls | Tokens |
|---|---|---|---|---|
| `run_20261229_231259` | gpt-5.4-mini | failed after 3 rounds | 27 | 599,401 |
| `run_20261229_232550` | gpt-5.4-mini | passed in round 2, rejected in review | 14 | 258,335 |
| `run_20261229_233837` | gpt-5.4-mini | failed after 3 rounds | 37 | 1,167,663 |
| `run_20261229_234717` | gpt-5.4-mini | failed after 3 rounds | 37 | 1,083,666 |
| `run_20261229_235353` | gpt-5.4 | passed in round 1, rejected in review | 9 | 152,637 |
| `run_20261230_000430` | gpt-5.4 | passed in round 1, Hebrew could be better | 15 | 328,955 |
| `run_20261230_171434` | gpt-5.4 | passed in round 1, rejected in review | 19 | 470,576 |
| `run_20261230_180854` | gpt-5.4 | passed in round 2, **submitted** | 16 | 413,921 |

| After run | What was wrong | What we changed |
|---|---|---|
| 1 | One format error hid all the other problems, so the agent fixed them one at a time | All problems are reported together, each with a way to fix it |
| 2 | Wrong facts in the comparison, and level 4 did not use the shared example | A facts table in the source notes, and checks for the shared example |
| 3 | The agent broke its own JSON while fixing one long line of code | Code is stored line by line, and an edit that breaks the JSON is undone |
| 4 | The model fixed clear problems in the wrong way | A stronger model, clearer messages, slightly longer text limits |
| 5 | A slide printed ready-made text as if the agent wrote it, and level 1 showed no model call | A check for faked output, and a required model slide at level 1 |
| 6 | Some sentences sounded translated from English | Before-and-after Hebrew examples in the Skill, a clearer brief |
| 7 | Routing, a middleware example and sub-agents were named but not explained, and the level 4 example did not say which labs exist | Rules and checks for each of these, and display rules in the Skill |

## In the submitted run

Round 1 failed: two lines of code were too long. The agent changed only the code of those two slides, and
round 2 passed. See `evidence/final_run/`.

## Review of the final deck

All 24 slides were rendered with PowerPoint and read together with their notes, by Claude Code. No text is
cut off or overlapping. Small things were left as they are:

- Some code has no blank lines between its parts, and slide 6 has an extra space before a bracket.
- Some slides have free space at the bottom.
- Slide 9 works for a known lab. For an unknown lab the graph ends, as the notes say, but the last line then
  fails with a `KeyError`, because no topic was set.
- Slides 10 and 17 list routing as saved. LangGraph runs the routing; the developer still designs it, as slide
  8 says.

## PDF

Exported from `final/deck.pptx` by PowerPoint through `prepare_submission.py`, with no edits.
