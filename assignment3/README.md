# Assignment 3 - a Deep Agent that builds a Hebrew teaching deck

One Deep Agent reads a short order (`brief.json`) and a Skill (`SKILL.md`), writes a slide plan
(`outline.json`), and builds a 24-slide Hebrew PowerPoint about the four LangChain levels. Python checks
the result and sends problems back to the agent, for at most two fix rounds.

```
brief.json + SKILL.md -> agent -> outline.json -> build_deck -> deck.pptx -> checks -> done, or fix and try again
```

## Look at the result first (no install, no cost)

| What | Where |
|---|---|
| The deck | `final/deck.pptx`, `final/deck.pdf` |
| The slide plan the agent wrote | `workspace/outline.json` |
| Proof of the run that made it | `evidence/final_run/` |
| Three kinds of failure on purpose (five cases) | `evidence/failure_demos/report.md` |
| Earlier runs, failed ones included | `evidence/earlier_runs/` |
| What people changed, and why | `changes.md` |

## Install

Python 3.12. The commands use Windows paths. On Mac or Linux write `.venv/bin/python` instead.

With [uv](https://docs.astral.sh/uv/), which also gets Python 3.12 if it is missing:

```powershell
cd assignment3
uv venv --python 3.12
uv pip install -r requirements.txt
```

Without uv, when Python 3.12 is already installed:

```powershell
cd assignment3
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The direct libraries have fixed versions in `requirements.txt`. `requirements.lock.txt` lists every package of the
Windows environment that made the deck and passed all the tests. PowerPoint is needed only to export the PDF.

## Two ways to run

### 1. Without AI: rebuild and check the deck (free, no key)

```powershell
.venv\Scripts\python.exe rebuild_deck_without_ai.py
```

Builds a new deck from `workspace/outline.json`, runs the same checks as the agent's tool, and prints where
the file is.

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe show_failures.py
```

The first runs all the tests, with a scripted fake model, and takes a few minutes. The second breaks the deck on purpose and shows
what the checks catch.

### 2. With AI: the full process (paid)

Copy `.env.example` to `.env` and put your key in it:

| Variable | Needed for |
|---|---|
| `OPENAI_API_KEY` | The agent. Nothing else in this project needs it |

```powershell
.venv\Scripts\python.exe create_deck_with_ai.py
```

It takes a few minutes. The submitted run used 16 model calls and about 414,000 tokens. Every run gets its own
folder, `workspace/output/run_<time>/`, with the outline, deck and report of each round.

`assignment_03.ipynb` tells the same story step by step. Open it in VS Code or Jupyter and choose the Python
of `.venv`. "Run All" is free: the paid part runs only after you set `RUN_PAID_AGENT = True`.

## How it works

| Station | File in `deck_machine/` |
|---|---|
| The agent, its Skill and its one custom tool | `deck_agent.py` |
| What every slide must contain | `slide_format.py` |
| Is the outline complete and correct? | `outline_checks.py`, `scenario_checks.py` |
| Run the code examples that need no model | `example_runner.py` |
| Outline to PowerPoint | `powerpoint_builder.py`, `slide_templates.py` |
| Open the saved file again and check it | `powerpoint_checks.py` |
| Check, fix, check again | `fix_loop.py` |
| Files only inside the workspace | `safe_paths.py` |
| Log and proof that the Skill was used | `run_log.py`, `skill_proof.py` |
| All limits, sizes, colors and the model name | `settings.py` |

**Limits.** At most 2 fix rounds and 40 model calls for a whole run. If no deck passed the
checks before a limit was reached, the status is `failed`, with a list of the problems that are left. There is no AI evaluator, so evaluator
calls are 0: every check is ordinary Python. A failed network request may be retried twice by the OpenAI
client, and the log counts that as one call.

**Proof that the Skill was used.** The log records that the agent read the whole `SKILL.md`, with the file's
SHA-256. One rule appears only in the Skill: the last slide of each level has a title that starts with
"מתי בוחרים". The final report shows that all four levels follow it.

**File safety.** The agent can write only `outline.json`. `build_deck` checks its own paths: `output_name` is
a file name only, and absolute paths and `..` are refused. The agent has no shell.

## Pack a run for submission

```powershell
.venv\Scripts\python.exe prepare_submission.py <run folder name>
```

Copies the run's deck, outline, log and reports into `final/`, `workspace/` and `evidence/`, and exports the
PDF with PowerPoint. It refuses a failed run, a deck that was edited by hand, and a run made with another
Skill, brief or sources. Without PowerPoint, open `final/deck.pptx` in
any computer that has it and choose File > Export > PDF.

## Known limits

- **Python cannot judge meaning.** The checks cover structure, code, sources and layout. Facts and natural
  Hebrew still need a reader; see the review in `changes.md`.
- **The text fit check is an estimate.** The slides were also rendered in PowerPoint and reviewed one by one.
  Other programs may show other fonts.
- **Every AI run is different.** The same order gives another deck, and a run may fail.
- **Examples that call a model were not run.** Their slides say "להמחשה בלבד". Examples marked "נמדד בהרצה"
  were really run and their output was compared.
- **The example runner is not a full sandbox.** It blocks mistakes and simple tricks in generated code, but
  it is not a security wall against hostile code.

## Sources and licence

The sources are in `workspace/sources.json`, with address, type and the date they were checked. The deck's
code examples follow Labs 1-4 of the course by Ed Donner (MIT licence), and each code slide says whether its
code is copied, adapted or new. The idea of a slide-building tool with a Skill comes from the course's
`slide_kit.py` and `fleet-slide`. The builder, the checks and the Skill here are new.
