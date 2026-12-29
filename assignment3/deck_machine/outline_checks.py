"""Is the outline complete? Returns every problem found, not only the first."""

import ast
import re
from collections import Counter

from deck_machine import settings
from deck_machine.slide_format import Outline, Slide, parse_outline, parse_readable_slides
from deck_machine.slide_texts import is_shown_as_code
from deck_machine.text_fit import check_text_fits

# Unfinished work, wherever it appears.
PLACEHOLDER_PATTERN = re.compile(r"\b(?:TODO|TBD|FIXME|XXX)\b|(?i:lorem ipsum|\[insert[^\]]*\])")
# Template leftovers in a sentence. Real code uses these words and braces, so code is exempt.
PROSE_PLACEHOLDER_PATTERN = re.compile(
    r"(?i:\bplaceholder\b)|\{\{.*?\}\}|^\s*(?:\.\.\.|…|\?\?\?|\[להשלים\])\s*$"
)
NOT_LEVEL_CONTENT = {"title", "sources"}
CODE_FIELDS = {"code", "code_input", "expected_result"}
WEB_ADDRESS_PATTERN = re.compile(r"(?:https?://|www\.)\S+")
# Line breaks and tabs are fine in code fields. Other control and invisible characters never are.
FORBIDDEN_CHARACTER_PATTERN = re.compile(
    f"[\x00-\x08\x0b-\x1f\x7f-\x9f\ud800-\udfff{settings.INVISIBLE_CHARACTERS}]"
)


def read_outline(text: str, source_ids: set[str]) -> tuple[Outline | None, list[str]]:
    """A slide with a format error does not hide the problems of the other slides."""
    try:
        outline = parse_outline(text)
    except ValueError as error:
        slides, broken_ids = parse_readable_slides(text)
        return None, [*map(str, error.args), *_check_numbered_slides(slides, source_ids, broken_ids)]
    return outline, check_outline(outline, source_ids)


def check_outline(outline: Outline, source_ids: set[str]) -> list[str]:
    return [
        *check_slides(outline, source_ids),
        *check_slide_count(outline),
        *check_unique_ids(outline),
        *check_level_coverage(outline),
        *check_level_order(outline),
        *check_required_slides(outline),
        *check_sources_are_listed(outline),
    ]


def check_slides(outline: Outline, source_ids: set[str]) -> list[str]:
    """The rules every single slide must pass, whatever the size of the deck."""
    return _check_numbered_slides(list(enumerate(outline.slides, start=1)), source_ids)


def _check_numbered_slides(
    numbered_slides: list[tuple[int, Slide]], source_ids: set[str], unread_ids: set[str] = frozenset()
) -> list[str]:
    problems = []
    earlier_code_ids = set(unread_ids)
    for number, slide in numbered_slides:
        found = [
            *_check_notes(slide),
            *_check_sources_are_known(slide, source_ids),
            *_check_text_cleanliness(slide),
            *_check_text_limits(slide),
            *_check_code(slide, earlier_code_ids),
        ]
        # An oversized slide is already reported, so the finer fit estimate would only repeat it.
        found = found or check_text_fits(slide)
        problems += [f"Slide {number} ('{slide.id}'): {problem}" for problem in found]
        if slide.type == "code":
            earlier_code_ids.add(slide.id)
    return problems


def check_slide_count(outline: Outline) -> list[str]:
    count = len(outline.slides)
    if settings.MINIMUM_SLIDES <= count <= settings.MAXIMUM_SLIDES:
        return []
    return [
        f"The deck has {count} slides; it needs "
        f"{settings.MINIMUM_SLIDES} to {settings.MAXIMUM_SLIDES}"
    ]


def check_unique_ids(outline: Outline) -> list[str]:
    counts = Counter(slide.id for slide in outline.slides)
    return [f"Slide id '{slide_id}' is used {count} times" for slide_id, count in counts.items() if count > 1]


def check_level_coverage(outline: Outline) -> list[str]:
    problems = []
    for level, name in settings.LEVEL_NAMES.items():
        slides = [s for s in outline.slides if s.level == level and s.type not in NOT_LEVEL_CONTENT]
        label = f"Level {level} ({name})"
        if len(slides) < settings.MINIMUM_CONTENT_SLIDES_PER_LEVEL:
            problems.append(
                f"{label} has {len(slides)} content slides; it needs at least "
                f"{settings.MINIMUM_CONTENT_SLIDES_PER_LEVEL}"
            )
        problems += [f"{label} is missing {part}" for part in _find_missing_parts(slides)]
    return problems


def check_level_order(outline: Outline) -> list[str]:
    highest = 0
    problems = []
    for number, slide in enumerate(outline.slides, start=1):
        if slide.level is None:
            continue
        if slide.level < highest:
            problems.append(
                f"Slide {number} ('{slide.id}'): level {slide.level} comes after level {highest}; "
                "the levels must appear in order"
            )
        highest = max(highest, slide.level)
    return problems


def check_required_slides(outline: Outline) -> list[str]:
    slides = outline.slides
    requirements = {
        "a learning goals slide (topic 'goals')": any(s.topic == "goals" for s in slides),
        "an architecture diagram (diagram slide, topic 'architecture')": any(
            s.type == "diagram" and s.topic == "architecture" for s in slides
        ),
        "a comparison table of all levels (table slide, topic 'comparison', each level's "
        "number or name starting a row or a column header)": any(
            s.type == "table" and s.topic == "comparison" and _compares_every_level(s) for s in slides
        ),
        "a slide about how the deck was created (topic 'creation_process')": any(
            s.topic == "creation_process" for s in slides
        ),
        "a sources slide (type 'sources')": any(s.type == "sources" for s in slides),
    }
    return [f"The deck is missing {what}" for what, found in requirements.items() if not found]


def check_sources_are_listed(outline: Outline) -> list[str]:
    used = {source_id for slide in outline.slides for source_id in slide.source_ids}
    listed = {i for slide in outline.slides if slide.type == "sources" for i in slide.source_ids}
    if not listed:
        return []
    return [f"Source '{i}' is used but not listed on a sources slide" for i in sorted(used - listed)]


def find_placeholder(text: str, *, is_code: bool = False) -> str | None:
    match = PLACEHOLDER_PATTERN.search(text)
    if not match and not is_code:
        match = PROSE_PLACEHOLDER_PATTERN.search(text)
    return match.group(0) if match else None


def _compares_every_level(slide: Slide) -> bool:
    values = [cell for row in slide.table_rows for cell in row[1:]]
    # Marks such as ✓ and - are fine, but a table made only of dashes compares nothing.
    if not any(character.isalnum() or character == "✓" for cell in values for character in cell):
        return False
    labels = [*slide.table_header, *(row[0] for row in slide.table_rows if row)]
    found = {_find_level(label) for label in labels}
    return set(settings.LEVEL_NAMES) <= found


def _find_level(label: str) -> int | None:
    if number := re.match(r"\s*(?:רמה\s*)?([1-4])(?![\d.])", label):
        return int(number.group(1))
    # The longest name first, because one level name contains another.
    by_length = sorted(settings.LEVEL_NAMES.items(), key=lambda item: -len(item[1]))
    return next((level for level, name in by_length if name in label), None)


def _find_missing_parts(slides: list[Slide]) -> list[str]:
    parts = {
        "the mechanism and API (a slide with 'api_names')": any(s.api_names for s in slides),
        "a code example with input and expected result (a code slide)": any(
            s.type == "code" for s in slides
        ),
        "a limitation (a slide with 'limitation')": any(s.limitation for s in slides),
        "a suitable use case (a slide with 'use_case')": any(s.use_case for s in slides),
    }
    return [part for part, found in parts.items() if not found]


def _check_notes(slide: Slide) -> list[str]:
    words = len(WEB_ADDRESS_PATTERN.sub(" ", slide.speaker_notes).split())
    if words == 0:
        return ["has no speaker notes (web addresses do not count)"]
    if slide.type == "title":
        return []
    if settings.MINIMUM_NOTES_WORDS <= words <= settings.MAXIMUM_NOTES_WORDS:
        return []
    return [
        f"speaker notes have {words} words; they need "
        f"{settings.MINIMUM_NOTES_WORDS} to {settings.MAXIMUM_NOTES_WORDS}"
    ]


def _check_sources_are_known(slide: Slide, source_ids: set[str]) -> list[str]:
    return [f"unknown source id '{i}'" for i in slide.source_ids if i not in source_ids]


def _check_text_cleanliness(slide: Slide) -> list[str]:
    problems = []
    for field, text in _list_texts(slide):
        if placeholder := find_placeholder(text, is_code=is_shown_as_code(field, text)):
            problems.append(f"{field} contains placeholder text '{placeholder}'")
        if not text.strip():
            problems.append(f"{field} is empty")
        if FORBIDDEN_CHARACTER_PATTERN.search(text):
            problems.append(f"{field} contains a control or invisible character")
        if field not in CODE_FIELDS and ("\n" in text or "\t" in text):
            problems.append(f"{field} must be a single line")
    return problems


def _list_texts(slide: Slide):
    for field, value in slide.model_dump(exclude_none=True, exclude={"level"}).items():
        yield from _walk_texts(field, value)


def _walk_texts(field: str, value):
    if isinstance(value, str):
        yield field, value
    elif isinstance(value, list):
        for item in value:
            yield from _walk_texts(field, item)


def _check_text_limits(slide: Slide) -> list[str]:
    points = slide.points or []
    most_points = {
        "title": settings.MAXIMUM_POINTS_ON_TITLE_SLIDE,
        "diagram": settings.MAXIMUM_POINTS_ON_DIAGRAM_SLIDE,
    }.get(slide.type, settings.MAXIMUM_POINTS)
    cells = [cell for row in [slide.table_header or [], *(slide.table_rows or [])] for cell in row]
    return [
        *_check_length("title", slide.title, settings.MAXIMUM_TITLE_CHARACTERS),
        *_check_count("points", points, most_points),
        *[p for point in points for p in _check_length("a point", point, settings.MAXIMUM_POINT_CHARACTERS)],
        *_check_length("api_names", ", ".join(slide.api_names or []), settings.MAXIMUM_API_NAMES_CHARACTERS),
        *_check_length("limitation", slide.limitation or "", settings.MAXIMUM_CALLOUT_CHARACTERS),
        *_check_length("use_case", slide.use_case or "", settings.MAXIMUM_CALLOUT_CHARACTERS),
        *_check_block("code", slide.code, settings.MAXIMUM_CODE_LINES, settings.MAXIMUM_CODE_LINE_CHARACTERS),
        *_check_block(
            "code_input", slide.code_input,
            settings.MAXIMUM_CODE_INPUT_LINES, settings.MAXIMUM_SIDE_PANEL_LINE_CHARACTERS,
        ),
        *_check_block(
            "expected_result", slide.expected_result,
            settings.MAXIMUM_EXPECTED_RESULT_LINES, settings.MAXIMUM_SIDE_PANEL_LINE_CHARACTERS,
        ),
        *_check_table_shape(slide),
        *[p for cell in cells for p in _check_length("a table cell", cell, settings.MAXIMUM_TABLE_CELL_CHARACTERS)],
        *_check_count("boxes", slide.boxes or [], settings.MAXIMUM_DIAGRAM_BOXES),
        *[p for box in slide.boxes or [] for p in _check_length("a box", box, settings.MAXIMUM_DIAGRAM_BOX_CHARACTERS)],
        *(_check_count("source_ids", slide.source_ids, settings.MAXIMUM_SOURCES_PER_SLIDE)
          if slide.type == "sources" else []),
    ]


def _check_length(field: str, text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return []
    return [f"{field} is too long ({len(text)} characters, limit {limit}): '{text[:30]}...'"]


def _check_count(field: str, items: list, limit: int) -> list[str]:
    if len(items) <= limit:
        return []
    return [f"too many {field} ({len(items)}, limit {limit})"]


def _check_block(field: str, text: str | None, line_limit: int, character_limit: int) -> list[str]:
    if text is None:
        return []
    lines = text.rstrip("\n").split("\n")
    problems = [p for line in lines for p in _check_length(f"a line of {field}", line, character_limit)]
    if len(lines) > line_limit:
        problems.append(f"{field} has {len(lines)} lines, limit {line_limit}")
    return problems


def _check_table_shape(slide: Slide) -> list[str]:
    if slide.type != "table":
        return []
    problems = [
        *_check_count("table columns", slide.table_header, settings.MAXIMUM_TABLE_COLUMNS),
        *_check_count("table rows", slide.table_rows, settings.MAXIMUM_TABLE_ROWS),
    ]
    if any(len(row) != len(slide.table_header) for row in slide.table_rows):
        problems.append(f"every table row needs {len(slide.table_header)} cells, like the header")
    return problems


def _check_python_syntax(code: str) -> list[str]:
    try:
        ast.parse(code)
    except SyntaxError as error:
        return [f"code is not valid Python: line {error.lineno}, {error.msg}"]
    except (ValueError, RecursionError, MemoryError):
        return ["code is not valid Python: it cannot be read"]
    return []


def _check_code(slide: Slide, earlier_code_ids: set[str]) -> list[str]:
    if slide.type != "code":
        return []
    problems = []
    # Code with a forbidden character is already reported, and Python cannot even read some of them.
    if not FORBIDDEN_CHARACTER_PATTERN.search(slide.code):
        problems += _check_python_syntax(slide.code)
    if "\t" in slide.code:
        problems.append("code must be indented with spaces, not tabs")
    if slide.depends_on is not None and slide.depends_on not in earlier_code_ids:
        problems.append(f"depends_on '{slide.depends_on}' is not the id of an earlier code slide")
    return problems
