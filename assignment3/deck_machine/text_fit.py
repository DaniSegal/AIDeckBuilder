"""Will the text fit its box? Estimated from character widths, so every computer agrees."""

import math

from deck_machine import settings
from deck_machine.slide_format import Slide, Source
from deck_machine.slide_texts import (
    describe_code,
    is_shown_as_code,
    list_callouts,
    shorten_address,
    split_lines,
)
from deck_machine.text_direction import contains_hebrew

# Arial advance widths in thousandths of the font size, measured once from the font file.
REGULAR_WIDTHS = {
    191: "'", 222: "ijl’", 236: "׳", 247: "וין", 260: "|", 278: " !,./:;I[\\]ft", 333: "()-`r·“”",
    334: "{}", 353: "נ", 355: '"▪', 382: "ז", 383: "־", 389: "*", 399: "ג", 417: "״", 461: "כץ",
    463: "ל", 469: "^", 479: "צ", 500: "Jcksvxyz", 508: "ד", 509: "ךר", 529: "ע", 542: "ב", 546: "פ",
    550: "ק", 556: "#$0123456789?L_abdeghnopqu–", 563: "א", 566: "ף", 574: "ס", 584: "+<=>~", 590: "ט",
    599: "חם", 601: "מ", 602: "ה", 611: "FTZ", 643: "ת", 667: "&ABEKPSVXY", 694: "ש", 722: "CDHNRUw",
    778: "GOQ", 815: "₪", 833: "Mm", 889: "%", 944: "W", 1015: "@",
}
BOLD_WIDTHS = {
    238: "'", 273: "וין", 276: "׳", 278: " ,./I\\ijl’", 280: "|", 333: "!()-:;[]`ft·", 355: "▪",
    386: "נ", 389: "*r{}", 413: "ז", 447: "־", 457: "ג", 474: '"', 491: "כ", 496: "ל", 500: "zץ“”",
    504: "״", 512: "צ", 521: "ךר", 543: "ע", 550: "ד", 556: "#$0123456789J_aceksvxy–", 573: "ק",
    576: "ב", 583: "א", 584: "+<=>^~", 587: "פ", 594: "ף", 611: "?FLTZbdghnopquם", 613: "ס", 614: "ה",
    616: "ח", 626: "ט", 630: "מ", 667: "EPSVXY", 673: "ת", 715: "ש", 722: "&ABCDHKNRU", 778: "GOQw",
    818: "₪", 833: "M", 889: "%m", 944: "W", 975: "@",
}
UNKNOWN_CHARACTER_WIDTH = 1000
CODE_CHARACTER_WIDTH = 550
# Room for the small differences between this estimate and PowerPoint.
SAFETY_FACTOR = 1.02

_REGULAR = {character: width for width, group in REGULAR_WIDTHS.items() for character in group}
_BOLD = {character: width for width, group in BOLD_WIDTHS.items() for character in group}


def check_text_fits(content: Slide) -> list[str]:
    if content.type == "title":
        return [*_check_opening_title(content), *_check_subtitle(content)]
    problems = _check_one_line("title", content.title, settings.HEADING_TITLE_BOX[2] - 2 * settings.TEXT_MARGIN,
                               settings.TITLE_SIZE, bold=True)
    if content.type == "explanation":
        problems += _check_explanation(content)
    elif content.type == "code":
        problems += _check_code_slide(content)
    elif content.type == "table":
        problems += _check_table(content)
    elif content.type == "diagram":
        problems += _check_diagram(content)
    return problems


def check_sources_fit(sources: dict[str, Source]) -> list[str]:
    """With one line for each title and address, a full sources slide always has room."""
    width = settings.SOURCES_BOX[2] - 2 * settings.TEXT_MARGIN
    problems = []
    for source in sources.values():
        found = [
            *_check_one_line("title", source.title, width, settings.SMALL_TEXT_SIZE, bold=True),
            *_check_one_line("url", shorten_address(source.url), width, settings.SMALL_CODE_SIZE, code=True),
        ]
        problems += [f"Source '{source.id}' in {settings.SOURCES_FILE_NAME}: {problem}" for problem in found]
    return problems


def find_code_box_height(line_count: int) -> float:
    """As tall as the code needs, within the room the slide has."""
    needed = line_count * _line_height(settings.CODE_SIZE) + 4 * settings.TEXT_MARGIN
    return min(max(needed, settings.SHORTEST_CODE_BOX), settings.CODE_BOX[3])


def find_points_box(callout_count: int) -> tuple[float, float, float, float]:
    """Where the points of an explanation slide go: above its callouts."""
    left, top, width, _ = settings.POINTS_BOX
    height = settings.CALLOUTS_BOTTOM - settings.CALLOUT_STEP * callout_count - top - 0.1
    return left, top, width, height


def choose_points_style(points: list[str], box) -> tuple[int, int]:
    """Text size and space between points. The usual ones are what the fit check guarantees."""
    if len(points) <= settings.MOST_POINTS_FOR_LARGE_TEXT:
        left, top, width, height = box
        roomy_box = (left, top, width, height - settings.LARGE_TEXT_BOTTOM_GAP)
        for spacing in settings.LARGE_SPACES_BETWEEN_LINES_POINTS:
            needed, room = _measure_points(points, roomy_box, settings.LARGE_TEXT_SIZE, spacing, bulleted=True)
            if needed <= room:
                return settings.LARGE_TEXT_SIZE, spacing
    return settings.TEXT_SIZE, settings.SPACE_BETWEEN_LINES_POINTS


def _check_opening_title(content: Slide) -> list[str]:
    _, _, width, height = settings.OPENING_TITLE_BOX
    size = settings.OPENING_TITLE_SIZE
    lines = _count_lines(content.title, width - 2 * settings.TEXT_MARGIN, size, bold=True)
    return _report_block("title", [content.title], lines, _count_room(height, size))


def _check_subtitle(content: Slide) -> list[str]:
    return _check_points("points", content.points or [], settings.SUBTITLE_BOX, bulleted=False)


def _check_explanation(content: Slide) -> list[str]:
    callouts = list_callouts(content)
    text_width = settings.POINTS_BOX[2] - settings.TEXT_MARGIN - settings.CALLOUT_TEXT_MARGIN
    return [
        *_check_points("points", content.points, find_points_box(len(callouts)), bulleted=True),
        *[p for name, text in callouts for p in _check_one_line(name, text, text_width, settings.SMALL_TEXT_SIZE)],
    ]


def _check_points(field: str, points: list[str], box, *, bulleted: bool) -> list[str]:
    if not points:
        return []
    size, spacing = settings.TEXT_SIZE, settings.SPACE_BETWEEN_LINES_POINTS
    return _report_block(field, points, *_measure_points(points, box, size, spacing, bulleted=bulleted))


def _measure_points(points: list[str], box, size: int, spacing: int, *, bulleted: bool) -> tuple[int, int]:
    """The lines the points need and the lines there is room for."""
    _, _, width, height = box
    width -= 2 * settings.TEXT_MARGIN + (settings.BULLET_INDENT_INCHES if bulleted else 0)
    lines = sum(_count_lines(point, width, size) for point in points)
    return lines, _count_room(height - (len(points) - 1) * spacing / 72, size)


def _check_code_slide(content: Slide) -> list[str]:
    code_width = settings.CODE_BOX[2] - 2 * settings.CODE_MARGIN
    problems = [
        p for line in split_lines(content.code)
        for p in _check_one_line("a line of code", line, code_width, settings.CODE_SIZE, code=True)
    ]
    for field, box in (("code_input", settings.CODE_INPUT_BOX), ("expected_result", settings.EXPECTED_RESULT_BOX)):
        problems += _check_side_panel(field, getattr(content, field), box)
    # The longest note the slide can get: it continues the code of a two-digit slide.
    note = describe_code(content.code_origin, settings.MAXIMUM_SLIDES if content.depends_on else None)
    width = settings.CODE_NOTE_BOX[2] - 2 * settings.TEXT_MARGIN
    return problems + _check_one_line("code note", note, width, settings.SMALL_TEXT_SIZE)


def _check_side_panel(field: str, text: str, box) -> list[str]:
    _, _, width, height = box
    as_code = is_shown_as_code(field, text)
    size = settings.SMALL_CODE_SIZE if as_code else settings.SMALL_TEXT_SIZE
    width -= 2 * (settings.CODE_MARGIN if as_code else settings.TEXT_MARGIN)
    lines = split_lines(text)
    needed = sum(_count_lines(line, width, size, code=as_code) for line in lines)
    return _report_block(field, lines, needed, _count_room(height, size))


def _check_table(content: Slide) -> list[str]:
    column_width = settings.TABLE_WIDTH / len(content.table_header) - 2 * settings.TEXT_MARGIN
    size = settings.SMALL_TEXT_SIZE
    total_height = 0
    problems = []
    for row_number, row in enumerate([content.table_header, *content.table_rows]):
        bold = row_number == 0
        for cell in row:
            problems += _check_words("a table cell", cell, column_width, size, bold=bold)
        lines = max(_count_lines(cell, column_width, size, bold=bold) for cell in row)
        total_height += max(settings.TABLE_ROW_HEIGHT, lines * _line_height(size) + 0.1)
    if settings.TABLE_CORNER[1] + total_height > settings.TABLE_BOTTOM_LIMIT:
        problems.append("table_rows do not fit the slide. Shorten the longest cells or remove a row")
    return problems


def _check_diagram(content: Slide) -> list[str]:
    count = len(content.boxes)
    width = settings.diagram_box_width(count) - 2 * settings.DIAGRAM_BOX_MARGIN
    height = settings.DIAGRAM_BOXES_AREA[3]
    size = settings.SMALL_TEXT_SIZE
    problems = []
    for text in content.boxes:
        problems += _check_words(f"a word in a diagram of {count} boxes", text, width, size)
        problems += _report_block("a box", [text], _count_lines(text, width, size), _count_room(height, size))
    return problems + _check_points("points", content.points or [], settings.DIAGRAM_POINTS_BOX, bulleted=True)


def _report_block(field: str, texts: list[str], needed: int, room: int) -> list[str]:
    if needed <= room:
        return []
    characters = sum(len(text) for text in texts)
    excess = math.ceil(characters * (needed - room) / needed)
    return [
        f"{field} does not fit its box: it needs {needed} lines and there is room for {room}. "
        f"Shorten it by about {excess} characters"
    ]


def _check_one_line(field: str, text: str, width: float, size: int, *, bold=False, code=False) -> list[str]:
    needed = _measure(text, size, bold=bold, code=code)
    if needed <= width:
        return []
    excess = math.ceil(len(text) * (needed - width) / needed)
    return [f"{field} is wider than its box. Shorten it by about {excess} characters: '{text[:30]}...'"]


def _check_words(field: str, text: str, width: float, size: int, *, bold=False) -> list[str]:
    return [
        f"{field} is too long to stay unbroken: '{word[:40]}'. Use a shorter word"
        for word in text.split()
        if _measure(word, size, bold=bold) > width
    ]


def _count_room(height: float, size: int) -> int:
    return int((height - 0.1) / _line_height(size))


def _line_height(size: int) -> float:
    return size * settings.LINE_HEIGHT_PER_FONT_SIZE / 72


def _count_lines(text: str, width: float, size: int, *, bold=False, code=False) -> int:
    """Wraps at spaces like PowerPoint does, and inside a word only when the word alone is too wide."""
    lines, used = 1, 0.0
    space = _measure(" ", size, bold=bold, code=code)
    for word in text.split(" "):
        word_width = _measure(word, size, bold=bold, code=code)
        if used and used + space + word_width <= width:
            used += space + word_width
            continue
        if used:
            lines += 1
        lines += max(math.ceil(word_width / width), 1) - 1
        used = word_width % width if word_width > width else word_width
    return lines


def _measure(text: str, size: int, *, bold=False, code=False) -> float:
    """Width in inches."""
    widths = _BOLD if bold else _REGULAR
    total = sum(
        CODE_CHARACTER_WIDTH if code and not contains_hebrew(character)
        else widths.get(character, UNKNOWN_CHARACTER_WIDTH)
        for character in text
    )
    return total * SAFETY_FACTOR * size / 1000 / 72
