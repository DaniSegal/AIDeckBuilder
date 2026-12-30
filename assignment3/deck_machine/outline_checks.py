"""Is the outline complete? Returns every problem found, not only the first."""

import ast
import re
from collections import Counter

from deck_machine import settings
from deck_machine.faked_output import find_faked_prints
from deck_machine.input_use import find_ignored_inputs
from deck_machine.level_names import check_level_names
from deck_machine.slide_format import (
    Outline,
    ReadSlide,
    Slide,
    find_shape_problems,
    list_required_fields,
    read_slides,
)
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


def read_outline(text: str, source_ids: set[str]) -> tuple[Outline | None, list[int], list[str]]:
    """Every problem of the outline at once.

    Also returns the slides that could be read, with their numbers, so their examples can be checked.
    """
    try:
        reading = read_slides(text)
    except ValueError as error:
        return None, [], [str(argument) for argument in error.args]
    outline = Outline.model_construct(slides=[read.slide for read in reading.slides])
    numbers = [read.number for read in reading.slides]
    unread_fields = frozenset().union(*(read.unread_fields for read in reading.slides))
    problems = [
        *reading.problems,
        *_check_read_slides(reading.slides, source_ids, reading.unread_ids),
        *check_slide_count(reading.slide_count),
        *check_unique_ids(outline),
        *check_level_order(outline, numbers),
        # A slide that could not be read may be exactly the one that would be called missing.
        *(_find_what_the_deck_lacks(outline, unread_fields) if reading.is_complete else []),
    ]
    return outline, numbers, problems


def check_outline(outline: Outline, source_ids: set[str]) -> list[str]:
    numbers = list(range(1, len(outline.slides) + 1))
    return [
        *check_slides(outline, source_ids),
        *check_slide_count(len(outline.slides)),
        *check_unique_ids(outline),
        *check_level_order(outline, numbers),
        *_find_what_the_deck_lacks(outline),
    ]


def check_slides(outline: Outline, source_ids: set[str]) -> list[str]:
    """The rules every single slide must pass, whatever the size of the deck."""
    slides = [ReadSlide(number, slide) for number, slide in enumerate(outline.slides, start=1)]
    return _check_read_slides(slides, source_ids)


def _check_read_slides(
    slides: list[ReadSlide], source_ids: set[str], unread_ids: set[str] = frozenset()
) -> list[str]:
    problems = []
    earlier_code_ids = set(unread_ids)
    for read in slides:
        slide = read.slide
        unfinished = [*read.value_problems, *find_shape_problems(slide, read.unread_fields)]
        oversized = _check_text_limits(slide)
        found = [
            *unfinished,
            *_check_point_count(slide),
            *_check_notes(slide),
            *_check_sources_are_known(slide, source_ids),
            *_check_text_cleanliness(slide),
            *oversized,
            *_check_code(slide, earlier_code_ids),
        ]
        # The fit estimate needs a whole slide, and would only repeat a limit that was already reported.
        if not unfinished and not oversized:
            found += check_text_fits(slide)
        problems += [f"Slide {read.number} ('{slide.id}'): {problem}" for problem in found]
        if slide.type == "code":
            earlier_code_ids.add(slide.id)
    return problems


def _find_what_the_deck_lacks(outline: Outline, unread_fields: frozenset[str] = frozenset()) -> list[str]:
    """A check is skipped when a value it reads could not be read, so it cannot report falsely."""
    checks = {
        check_level_coverage: {"level", "api_names", "limitation", "use_case", "result_kind"},
        check_required_calls: {"level", "code"},
        check_level_names: {"level", "points", "api_names"},
        check_required_slides: {"topic", "table_header", "table_rows"},
        check_sources_are_listed: {"source_ids"},
    }
    return [
        problem
        for check, fields_read in checks.items()
        if not fields_read & unread_fields
        for problem in check(outline)
    ]


def check_slide_count(count: int) -> list[str]:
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
        kinds = [s.result_kind for s in slides if s.type == "code"]
        # A slide without a result_kind is already reported, and it may be the measured one.
        if level in settings.MEASURED_LEVELS and "measured" not in kinds and None not in kinds:
            problems.append(
                f"{label} is missing a measured code example (a code slide with result_kind "
                "'measured', whose code needs no model)"
            )
    return problems


def check_required_calls(outline: Outline) -> list[str]:
    """Some levels are named by their building blocks, so one code slide must show them in use."""
    problems = []
    for level, names in settings.REQUIRED_CALLS_BY_LEVEL.items():
        codes = [s.code for s in outline.slides if s.type == "code" and s.level == level and s.code]
        # A level without any code slide is already reported.
        if codes and not any(set(names) <= _find_called_names(code) for code in codes):
            problems.append(
                f"Level {level} ({settings.LEVEL_NAMES[level]}) is missing a code slide that calls "
                f"{' and '.join(names)}: use it in the level's code example, or add the code slide the Skill "
                "describes for this"
            )
    return problems


def check_level_order(outline: Outline, numbers: list[int]) -> list[str]:
    highest = 0
    problems = []
    for number, slide in zip(numbers, outline.slides):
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
    if not listed or not used - listed:
        return []
    return [
        f"Sources used but not listed on a sources slide: {', '.join(sorted(used - listed))}. Add them to a "
        f"sources slide, at most {settings.MAXIMUM_SOURCES_PER_SLIDE} on each, with another sources slide if "
        "needed. Do not remove them from the slides that use them"
    ]


def find_placeholder(text: str, *, is_code: bool = False) -> str | None:
    match = PLACEHOLDER_PATTERN.search(text)
    if not match and not is_code:
        match = PROSE_PLACEHOLDER_PATTERN.search(text)
    return match.group(0) if match else None


def _compares_every_level(slide: Slide) -> bool:
    # A table that is still empty is reported on its slide, not as a missing table.
    if not slide.table_header or not slide.table_rows:
        return True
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


def _find_called_names(code: str) -> set[str]:
    """The names of the functions and methods the code calls: f() gives f, a.f() gives f."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return set()
    return {
        getattr(node.func, "id", getattr(node.func, "attr", ""))
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
    }


def _check_point_count(slide: Slide) -> list[str]:
    points = slide.points or []
    minimum = _find_minimum_points(slide)
    # An explanation slide without any points is already reported as an empty field.
    if len(points) >= minimum or (not points and slide.type == "explanation"):
        return []
    return [f"too few points ({len(points)}, at least {minimum}): add full sentences about how it works"]


def _find_minimum_points(slide: Slide) -> int:
    if slide.type == "diagram" and slide.topic == "architecture":
        return settings.MINIMUM_POINTS_ON_ARCHITECTURE_SLIDE
    if slide.type != "explanation":
        return 0
    if slide.topic == "goals":
        return settings.MINIMUM_POINTS_ON_GOALS_SLIDE
    return settings.MINIMUM_POINTS_ON_EXPLANATION_SLIDE


def _check_notes(slide: Slide) -> list[str]:
    # Empty notes are reported as an empty field.
    if not slide.speaker_notes.strip():
        return []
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
        # A required field that is empty is reported with what to write there.
        if not text.strip() and not (field in list_required_fields(slide.type) and getattr(slide, field) == text):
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
        *_check_block(
            "code", slide.code, settings.MAXIMUM_CODE_LINES, settings.MAXIMUM_CODE_LINE_CHARACTERS,
            fewer_lines="remove what this slide does not need, or move part of it to another code slide "
            "that uses depends_on",
            shorter_line="break it inside brackets or put a value in a short variable first, "
            "without going over the line limit",
        ),
        *_check_block(
            "code_input", slide.code_input,
            settings.MAXIMUM_CODE_INPUT_LINES, settings.MAXIMUM_SIDE_PANEL_LINE_CHARACTERS,
            fewer_lines="keep only the assignments that the code reads",
            shorter_line="use a shorter value",
        ),
        *_check_block(
            "expected_result", slide.expected_result,
            settings.MAXIMUM_EXPECTED_RESULT_LINES, settings.MAXIMUM_SIDE_PANEL_LINE_CHARACTERS,
            fewer_lines="print less",
            shorter_line="break the result into lines, and print them that way",
        ),
        *_check_table_shape(slide),
        *[p for cell in cells for p in _check_length("a table cell", cell, settings.MAXIMUM_TABLE_CELL_CHARACTERS)],
        *_check_count("boxes", slide.boxes or [], settings.MAXIMUM_DIAGRAM_BOXES),
        *[p for box in slide.boxes or [] for p in _check_length("a box", box, settings.MAXIMUM_DIAGRAM_BOX_CHARACTERS)],
        *_check_sources_slide_room(slide),
    ]


def _check_sources_slide_room(slide: Slide) -> list[str]:
    limit = settings.MAXIMUM_SOURCES_PER_SLIDE
    if slide.type != "sources" or len(slide.source_ids) <= limit:
        return []
    return [
        f"too many source_ids ({len(slide.source_ids)}, limit {limit}): keep these here "
        f"({', '.join(slide.source_ids[:limit])}) and add another sources slide for the rest "
        f"({', '.join(slide.source_ids[limit:])}), at most {limit} on each. Do not remove a source that "
        "another slide uses"
    ]


def _check_length(field: str, text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return []
    return [f"{field} is too long ({len(text)} characters, limit {limit}): '{text[:30]}...'"]


def _check_count(field: str, items: list, limit: int) -> list[str]:
    if len(items) <= limit:
        return []
    return [f"too many {field} ({len(items)}, limit {limit})"]


def _check_block(
    field: str, text: str | None, line_limit: int, character_limit: int, *, fewer_lines: str, shorter_line: str
) -> list[str]:
    """Every message names both limits, so that fixing one does not break the other."""
    if text is None:
        return []
    lines = text.rstrip("\n").split("\n")
    problems = [
        f"a line of {field} is too long ({len(line)} characters, limit {character_limit}; at most "
        f"{line_limit} lines): {shorter_line}: '{line[:30]}...'"
        for line in lines
        if len(line) > character_limit
    ]
    if len(lines) > line_limit:
        problems.append(
            f"{field} has {len(lines)} lines, limit {line_limit} (and {character_limit} characters per line): "
            f"{fewer_lines}"
        )
    return problems


def _check_table_shape(slide: Slide) -> list[str]:
    if slide.type != "table" or slide.table_header is None or slide.table_rows is None:
        return []
    problems = [
        *_check_count("table columns", slide.table_header, settings.MAXIMUM_TABLE_COLUMNS),
        *_check_count("table rows", slide.table_rows, settings.MAXIMUM_TABLE_ROWS),
    ]
    if any(len(row) != len(slide.table_header) for row in slide.table_rows):
        problems.append(f"every table row needs {len(slide.table_header)} cells, like the header")
    return problems


def _check_python_syntax(field: str, code: str) -> list[str]:
    # Code with a forbidden character is already reported, and Python cannot even read some of them.
    if FORBIDDEN_CHARACTER_PATTERN.search(code):
        return []
    try:
        ast.parse(code)
    except SyntaxError as error:
        return [f"{field} is not valid Python: line {error.lineno}, {error.msg}"]
    except (ValueError, RecursionError, MemoryError):
        return [f"{field} is not valid Python: it cannot be read"]
    return []


def _check_code(slide: Slide, earlier_code_ids: set[str]) -> list[str]:
    if slide.type != "code":
        return []
    problems = [
        *_check_python_syntax("code", slide.code or ""),
        *_check_python_syntax("code_input", slide.code_input or ""),
    ]
    problems += find_ignored_inputs(slide.code_input or "", slide.code or "")
    problems += find_faked_prints(slide.code or "", slide.expected_result or "")
    if "\t" in (slide.code or ""):
        problems.append("code must be indented with spaces, not tabs")
    if slide.depends_on is not None and slide.depends_on not in earlier_code_ids:
        problems.append(f"depends_on '{slide.depends_on}' is not the id of an earlier code slide")
    return problems
