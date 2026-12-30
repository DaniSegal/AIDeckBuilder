---
name: four-levels-he-deck
description: Create a technical Hebrew presentation explaining the four LangChain abstraction levels (building blocks, LangGraph, create_agent, Deep Agents), with code, sources, speaker notes and validation, by writing outline.json and building it with build_deck.
---

# Four levels deck

## When to use
Use it for a full teaching deck in Hebrew about the four levels. Do not use it for a single slide,
another topic, or a question that needs only a text answer.

## Workflow
1. Plan with `write_todos`.
2. Read `/brief.json`: audience, goals, shared scenario, creation facts, allowed source ids.
3. Read `/sources.json` and `/source_notes.md`. State only API facts that the notes support.
4. Write the whole deck to `/outline.json` with one `write_file` call. Write the JSON indented, one
   field per line and one line of code per line, like the examples below. A fix then changes one
   short line: give `edit_file` that whole line as it stands, and nothing around it.
5. Check the outline before building: the code slides against "What each code slide holds" and
   "Common mistakes", the sentences against "Writing", and every source id against the sources slides.
6. Call `build_deck("/outline.json", "deck.pptx")` once, alone in its message.
7. Stop and report the status and the remaining problems. Fix rounds are started for you.

## Deck structure (23 slides, or 24 with a second sources slide)
1. Opening (`title`, topic `opening`). Its subtitle or second point says what the shared example
   does: a tool that finds the topic of each course lab, built at all four levels.
2. Learning goals (`explanation`, topic `goals`), four points: how the four levels build on each
   other; the central API of each, on one scenario; what each saves and what stays with the
   developer; how to choose a level for a task.
3. Architecture (`diagram`, topic `architecture`), a box per level and two or three points: each
   level is built on the ones before it; a higher level gives more convenience and less control.
4. Levels 1, 2, 3, 4 in this order, three slides each, and four at level 1, which has a second
   code slide that shows the model, a message and a tool call:
   - mechanism: `explanation` with `api_names`, `limitation` and four points, each naming a real
     part of the mechanism and what it does;
   - code: `code`, see "What each code slide holds";
   - choosing: `explanation` with `use_case`, the last slide of the level, its title starting with
     "מתי בוחרים": "מתי בוחרים באבני בניין", "מתי בוחרים ב־LangGraph", "מתי בוחרים ב־create_agent",
     "מתי בוחרים ב־Deep Agents". One point starts "נחסך:", one starts "נשאר באחריות המפתח:", one says
     when not to use the level, and a fourth gives one concrete task from the shared example (the
     course labs), not a second wording of `use_case`. All agree with the level's row in the table of
     the source notes.

   The mechanism slide of these levels must also explain, each by its exact name in a point:
   - level 2, routing: one point on `add_edge` and how a node returns the state fields it updates,
     one point on `add_conditional_edges`;
   - level 3: one concrete mechanism, `ModelCallLimitMiddleware` or `checkpointer=InMemorySaver()`
     with a `thread_id`, also listed by that name in `api_names` (never a bare "Middleware");
   - level 4: the `task` tool, which hands a sub-task to a sub-agent with its own context, when the
     agent needs it.
   State is kept between calls only with a checkpointer: never say that LangGraph or `create_agent`
   saves it on its own. Say nothing on this slide about `result["files"]`; the code slide shows it.
5. Comparison (`table`, topic `comparison`): every level's number or name starts a row or heads a
   column, for example `"1 · אבני בניין"`. What is saved and what stays say the same as the level's
   "מתי בוחרים" slide, in fewer words. Never "everything" or "nothing".
6. How to choose (`explanation`, topic `comparison`): a higher level is not better by itself.
7. Three slides with topic `creation_process`, using `creation_process_facts` of the brief:
   - the Skill (`explanation`): what `SKILL.md` holds (structure, format, limits), and that the
     agent reads all of it before writing;
   - the process (`diagram`): from the brief and the Skill, through writing `outline.json`, building
     and checking, to at most two fix rounds;
   - the checks (`explanation`): examples that need no model are really run and their output is
     compared; the saved file is reopened and checked; sources and limits are checked.
8. Summary (`explanation`, topic `summary`): what each level takes off the developer, and how to
   choose.
9. Sources (`sources`, topic `sources`): list every source id used anywhere, at most six on one
   sources slide, on at most two sources slides (12 source ids). The notes say that the course code is by
   Ed Donner, MIT licence.

A chapter `title` slide is optional and does not count as one of a level's slides.

## Outline format
`/outline.json` is `{"slides": [ ... ]}`. Every slide has `id` (unique, English), `type`, `title`,
`speaker_notes`, `source_ids`, and exactly one of `level` (1-4) or `topic` (`opening`, `goals`,
`architecture`, `comparison`, `creation_process`, `summary`, `sources`). No other fields.

`title` (optional `points`):
```json
{
  "id": "opening",
  "type": "title",
  "topic": "opening",
  "title": "ארבע רמות ב־LangChain",
  "points": ["מדריך קצר למפתחי Python"],
  "speaker_notes": "פתיחה.",
  "source_ids": ["lab1"]
}
```
`explanation` (`points`; optional `api_names`, `limitation`, `use_case`):
```json
{
  "id": "l1_mechanism",
  "type": "explanation",
  "level": 1,
  "title": "המודל מבקש, הקוד מריץ",
  "points": [
    "הפונקציה invoke מקבלת הודעות ומחזירה הודעה מסוג AIMessage",
    "הפונקציה bind_tools מוסרת למודל את שם הכלי, תיאורו והארגומנטים",
    "בקשה לכלי מופיעה בשדה tool_calls עם שם, ארגומנטים ומזהה",
    "הקוד שלנו מריץ את הכלי ומחזיר ToolMessage עם אותו מזהה"
  ],
  "api_names": ["ChatOpenAI", "bind_tools"],
  "limitation": "את לולאת הכלים כותבים לבד",
  "speaker_notes": "המודל לא מריץ כלי בעצמו. הוא רק מבקש, והקוד שלנו מחליט אם להריץ. אחרי ההרצה מחזירים לו הודעת ToolMessage, ורק אז הוא יכול לנסח תשובה מלאה למשתמש.",
  "source_ids": ["lab1"]
}
```
`code` (all of `code`, `code_origin`, `depends_on`, `code_input`, `expected_result`, `result_kind`):
```json
{
  "id": "example_code",
  "type": "code",
  "level": 1,
  "title": "דוגמה קטנה",
  "code": [
    "loud = word.upper()",
    "",
    "print(loud)"
  ],
  "code_origin": "new",
  "depends_on": null,
  "code_input": [
    "word = \"lab\""
  ],
  "expected_result": [
    "LAB"
  ],
  "result_kind": "measured",
  "speaker_notes": "זו רק דוגמה לצורת השקופית. שורת הקלט מגדירה את המשתנה, הקוד משתמש בו, והתוצאה הצפויה היא בדיוק מה שמודפס כאשר מריצים את השורות האלה ברצף.",
  "source_ids": ["lab1"]
}
```
`table` (`table_header`, `table_rows`, every row as long as the header):
```json
{
  "id": "comparison",
  "type": "table",
  "topic": "comparison",
  "title": "השוואת הרמות",
  "table_header": ["רמה", "מה נחסך"],
  "table_rows": [["1 · אבני בניין", "ממשק אחיד למודל"]],
  "speaker_notes": "הטבלה מסכמת את ההבדלים. שימו לב שכל רמה חוסכת עבודה אחרת, ושאף אחת מהן לא מבטלת את האחריות לבדוק את התשובה, להגביל את העלות ולהגדיר הרשאות.",
  "source_ids": ["lab1"]
}
```
`diagram` (`boxes` in reading order; `points`, required on the architecture slide):
```json
{
  "id": "architecture",
  "type": "diagram",
  "topic": "architecture",
  "title": "כל רמה בנויה על קודמותיה",
  "boxes": ["אבני בניין", "תזמור", "סוכן", "מסגרת עבודה"],
  "points": [
    "כל שכבה משתמשת בשכבות שלפניה",
    "רמה גבוהה יותר נוחה יותר, ונותנת פחות שליטה"
  ],
  "speaker_notes": "כל שכבה נשענת על השכבה שלפניה. מי שעובד ברמה גבוהה עדיין משתמש באבני הבניין, ולכן כדאי להכיר אותן גם אם לא כותבים את לולאת הכלים בעצמכם.",
  "source_ids": ["lab1"]
}
```
`sources` (no content fields; `source_ids` is the list):
```json
{
  "id": "sources_1",
  "type": "sources",
  "topic": "sources",
  "title": "מקורות",
  "speaker_notes": "כאן נמצאים קישורי המעבדות והתיעוד שעליהם נשענת המצגת. קוד הקורס מאת Ed Donner ברישיון MIT, ודוגמאות שהותאמו ממנו מסומנות כך בכל שקופית קוד.",
  "source_ids": ["lab1", "lab2"]
}
```

## Code slides
- `code`, `code_input` and `expected_result` are lists with one string per line, as in the example
  above. An empty line is `""`.
- `code_origin`: `source` (copied), `adapted` (changed from a source), `new`.
- `code_input` is always Python, illustrations too: assignments on up to 3 short lines, such as
  `lab_id = "lab2"`. The code reads each of these names, and does not write the value again or give
  the name a new value.
- `result_kind` is `measured` only for code that needs no model, file or network. It is really run:
  for each slide in the `depends_on` chain, oldest first, its `code_input` then its `code`; then this
  slide's. Only what this slide's own code prints must equal `expected_result` exactly. Do not print
  sets or objects: their text changes from run to run.
- Anything that calls a model is `illustration`, with an `expected_result` that shows what the
  answer would look like. Do not mark code `illustration` to avoid fixing it.
- A measured slide may continue only measured slides. An illustration may continue a measured slide,
  never the reverse.
- Measured code may import only with `from X import Y`, from: `typing`, `typing_extensions`,
  `operator`, `dataclasses` (`dataclass`, `field`), `pydantic` (`BaseModel`, `Field`),
  `langchain.tools` (`tool`), `langchain.messages`, `langchain_core.tools` (`tool`),
  `langchain_core.messages`, `langgraph.graph`, `langgraph.graph.message`,
  `langgraph.checkpoint.memory`. No `open`, `eval`, `exec`, `getattr`, `.format` or names with `_` first
  after a dot. A type annotation names a type directly: no type aliases, no quoted type names.
- Every slide imports only real names from `typing`, `pydantic`, `operator`, `dataclasses`,
  `typing_extensions`, `langchain`, `langchain_core`, `langchain_openai`, `langgraph`, `deepagents`.

### What each code slide holds
One small idea per slide, the same names and values at every level.

| Slide | Holds | `code_input` | `result_kind`, `depends_on` |
|---|---|---|---|
| level 1 | `LAB_CATALOG`; `find_lab` as the `@tool`; `print(find_lab.invoke({"lab_id": lab_id}))`; no model | `lab_id` | `measured`, null |
| level 1, model | `ChatOpenAI`, `bind_tools([find_lab])`, a `HumanMessage` of `question`; prints each tool call's name and args | `question` | `illustration`, level 1 |
| level 2 | a graph that routes with `add_conditional_edges` to a node that calls `find_lab`, or to `END` | `lab_id` | `measured`, level 1 |
| level 3 | `create_agent` with `tools=[find_lab]`, asked `question` | `question` | `illustration`, level 1 |
| level 4 | `create_deep_agent` with `tools=[find_lab]` and a `system_prompt` naming the labs, given `task` | `task = "Write study_guide.md"` | `illustration`, level 1 |

- Both level 1 code slides are required. The model slide, and levels 2 to 4, depend on the first
  code slide of level 1, never on the model slide. They do not define `find_lab` again and do not
  wrap it in another tool.
- The message has its own name, so the input is not overwritten and lines stay short:
  `message = {"role": "user", "content": question}`, then `agent.invoke({"messages": [message]})`.
- At level 4 the agent knows only what it is told, so write
  `system_prompt="Cover lab1 to lab4. Use find_lab.",`. The `expected_result` shows the file name
  `study_guide.md` and all four labs.

The level 2 slide routes. It fits in 16 lines only without blank lines around the imports:
```python
def route(state: State) -> str:
    return "find" if state["lab_id"] in LAB_CATALOG else END

builder = StateGraph(State).add_node("find", find)
builder.add_conditional_edges(START, route)
builder.add_edge("find", END)
```
The level 1 model slide ends like this, after `llm = ChatOpenAI(...)`:
```python
model = llm.bind_tools([find_lab])
reply = model.invoke([HumanMessage(question)])
for call in reply.tool_calls:
    print(call["name"], call["args"])
```
The level 4 slide shows the file the agent really wrote. Without a `backend` argument no file is
written to disk: it is kept in `result["files"]`, under its path with a leading `/`:
```python
result = agent.invoke({"messages": [message]})
for path, file in result["files"].items():
    print(path)
    print(file["content"])
```

**Common mistakes.** Check the code of levels 1 to 4 for each of these before building:
- repeating `code_input` inside `code`: delete `lab_id = "lab2"` or `task = "..."` from `code`;
- wrapping `find_lab` in a new tool such as `find_lab_tool`: delete it and pass `tools=[find_lab]`;
- forgetting `tools=[find_lab]` in `create_deep_agent` at level 4;
- printing the expected result as fixed text, such as `print("study_guide.md")` or `print("# Labs")`:
  print a value that the code or the agent produced. A label beside such a value is fine.

## Writing
- Sentences are natural Hebrew, written as a Hebrew speaker would say them, not translated word for
  word. Use an English word only for a name in the code or the API: write "מצגת", not "deck", and
  "לולאת הסוכן", not "agent loop".
- A title is a clear statement of the slide's idea, about 35 characters.
- No period at the end of a point or a title. Speaker notes are ordinary sentences with periods.
- On slides write "דוגמאות שנמדדו בהרצה", not "measured", and "הנחיה", not "prompt".
- Put an English name whole inside the sentence: "הפונקציה create_agent בונה את הלולאה". Attach a
  Hebrew prefix with a makaf: `ה־State`, `ב־LangGraph`. Never put Hebrew words inside an English
  arrow chain or formula; for a flow use a `diagram`.
- Each text is one line: no line breaks inside a string.
- No emoji, no invisible direction marks, no placeholders such as TODO or "...".
- A point is a full sentence with a concrete mechanism or name, not a label of three or four words.
  No filler or praise, and never an invented fact or number.
- Speaker notes add what the slide does not say: explain the code or limitation and link to the
  previous level. Do not repeat the points. A list of addresses is not a note. To point back to the
  tool, write "שקופית הקוד הראשונה", never "השקופית הראשונה".
- Cite on each slide only the sources that support it.

**Say it the way a Hebrew speaker would.** Read every sentence aloud. If it sounds like translated
English, write the idea again from the start instead of replacing words. Examples:

| Not | But |
|---|---|
| נכיר את ה־API של כל רמה דרך אותו קטלוג מעבדות | נכיר את ה־API של כל רמה בעזרת אותה דוגמה: כלי שמוצא את הנושא של כל מעבדה בקורס |
| אותו תרחיש קורס, מארבע זוויות פיתוח | דוגמה אחת, ארבע דרכים לבנות אותה |
| נחסך: ממשק אחיד למודל | נחסך: כתיבת קוד נפרד לכל מודל |
| נשאר באחריות המפתח: כוונה, כלי עזר | נשאר באחריות המפתח: להגדיר מטרה ברורה ולכתוב כלים בטוחים |
| משימות קצרות סובלות כאן מעוד קריאות מודל | במשימה קצרה משלמים על קריאות מיותרות למודל |
| לא משתמשים ברמה הזאת לקריאה ישרה אחת | אם מספיקה קריאה אחת למודל, גרף הוא מיותר |
| הסוכן חוזר עד שאין עוד בקשות | הלולאה נמשכת עד שהמודל מפסיק לבקש כלים |
| בוחרים לפי צורת המשימה, לא לפי היוקרה של ההפשטה | בוחרים לפי מה שהמשימה דורשת, לא לפי מה שנשמע מתקדם |

- The course labs are "מעבדות הקורס" and `LAB_CATALOG` is "רשימת המעבדות". Never "קטלוג מעבדות".
  The first time the example appears, say in simple words what it does.
- After "נחסך:" and "נשאר באחריות המפתח:" name work that someone does, not a bare list of nouns.
- `use_case` is shown after the label "שימוש מתאים:", so it does not start with "מתאים": write
  "חילוץ נתונים בקריאה אחת למודל".
- A Hebrew word where one exists: "תת־סוכנים", "מערכת קבצים", "נקודות שמירה", not "sub-agents",
  "filesystem", "checkpoints". Names in the code stay in English.
- "רמה" is feminine: "ארבע רמות", "ארבע הרמות", never "ארבעת".
- A table heading is a whole phrase, such as "מתי מתאים", and never ends with a hanging "ל".

## Display rules
The builder applies these; keep texts short and unmixed so that it can.
- Hebrew is written right to left and aligned right. Code, API names and addresses are left to
  right; code is in the monospace font Consolas, Hebrew in Arial.
- Slide types: `title` opens the deck or a chapter; `explanation` for ideas; `code` for one runnable
  idea; `table` to compare; `diagram` for a flow or the layers; `sources` for the links.
- Density: one idea per slide. Shorten or split a text that does not fit; never expect smaller text.
- Font sizes in points:
- OPENING_TITLE_SIZE = 44
- TITLE_SIZE = 32
- TEXT_SIZE = 22
- SMALL_TEXT_SIZE = 18
- CODE_SIZE = 16
- SMALL_CODE_SIZE = 14
- MINIMUM_TEXT_SIZE = 18
- MINIMUM_CODE_SIZE = 14

## Limits
Exceeding one fails the build. Lengths are in characters.
- MINIMUM_SLIDES = 20
- MAXIMUM_SLIDES = 24
- MINIMUM_CONTENT_SLIDES_PER_LEVEL = 3
- MINIMUM_NOTES_WORDS = 20 (notes of every slide except `title`)
- MAXIMUM_NOTES_WORDS = 60
- MAXIMUM_TITLE_CHARACTERS = 40
- MAXIMUM_POINTS = 5 (with three callouts on a slide, use at most four)
- MINIMUM_POINTS_ON_EXPLANATION_SLIDE = 3
- MINIMUM_POINTS_ON_GOALS_SLIDE = 4
- MINIMUM_POINTS_ON_ARCHITECTURE_SLIDE = 2
- MAXIMUM_POINTS_ON_TITLE_SLIDE = 2
- MAXIMUM_POINTS_ON_DIAGRAM_SLIDE = 3
- MAXIMUM_POINT_CHARACTERS = 80
- MAXIMUM_CALLOUT_CHARACTERS = 85 (`limitation`, `use_case`)
- MAXIMUM_API_NAMES_CHARACTERS = 75 (all names joined)
- MAXIMUM_CODE_LINES = 16
- MAXIMUM_CODE_LINE_CHARACTERS = 62 (spaces, never tabs)
- MAXIMUM_CODE_INPUT_LINES = 3
- MAXIMUM_EXPECTED_RESULT_LINES = 7
- MAXIMUM_SIDE_PANEL_LINE_CHARACTERS = 32 (`code_input`, `expected_result`; put a longer
  result on several list items, and print it on separate lines in the code too)
- MAXIMUM_TABLE_COLUMNS = 4
- MAXIMUM_TABLE_ROWS = 5
- MAXIMUM_TABLE_CELL_CHARACTERS = 32
- MAXIMUM_DIAGRAM_BOXES = 5 (long names such as `create_deep_agent`: at most four boxes)
- MAXIMUM_DIAGRAM_BOX_CHARACTERS = 32
- MAXIMUM_SOURCES_PER_SLIDE = 6 (on a `sources` slide)
- MAXIMUM_FIX_ROUNDS = 2

## Fixing failures
Each problem names a slide, `Slide 9 ('id')`, or the whole deck. Change only what is named, with
`edit_file` on `/outline.json`, whole lines at a time. An edit that would break the JSON is undone:
send it again with the exact text. `write_file` replaces the file only in a fix round or when its JSON
is broken. Send several edits of different slides in one message: model calls are limited. Then call
`build_deck` once, alone in its message, and stop. After a successful build the outline cannot be
changed.
- Too long or does not fit: shorten that text; never drop a required field.
- Missing slide, level part or source: add or complete exactly that.
- Code fails or prints something else: fix the code, or correct `expected_result` to what it really
  prints. Mark it `illustration` only if it truly needs a model.
- Unknown import: use a name from the source notes. In `measured` code, use only names from the
  measured imports listed under "Code slides".
- Invalid JSON: fix the named line and column. A refused build does not use up the round's build.
There are at most two fix rounds. If a problem stays, report it; never claim success.
