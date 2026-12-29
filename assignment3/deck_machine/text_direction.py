"""Hebrew is written right-to-left and code left-to-right.

python-pptx has no right-to-left API, so the direction is set directly in the XML.
PowerPoint places brackets and signs correctly only when every left-to-right phrase
is its own English run, and every Hebrew phrase inside code its own Hebrew run.
"""

import re

from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Pt

from deck_machine import settings
from deck_machine.language_parts import find_english_parts, find_hebrew_parts_in_code

HEBREW_PATTERN = re.compile("[\u0590-\u05ff]")


def contains_hebrew(text: str) -> bool:
    return bool(HEBREW_PATTERN.search(text))


def write_hebrew(paragraph, text: str, *, size: int, color=None, bold: bool = False, alignment=PP_ALIGN.RIGHT):
    """A right-to-left paragraph. English phrases and code stay readable inside it."""
    _set_direction(paragraph, right_to_left=True, alignment=alignment)
    for part, language in _split_runs(text, find_english_parts(text), "en-US", "he-IL"):
        run = _add_run(paragraph, part, language, size=size, font=settings.TEXT_FONT)
        run.font.bold = bold
        if color is not None:
            run.font.color.rgb = color


def write_code(paragraph, text: str, *, size: int, color, alignment=PP_ALIGN.LEFT):
    """A left-to-right paragraph in the monospace font."""
    _set_direction(paragraph, right_to_left=False, alignment=alignment)
    # An empty line still needs one run, so that it has a font and a size.
    parts = _split_runs(text, find_hebrew_parts_in_code(text), "he-IL", "en-US") or [("", "en-US")]
    for part, language in parts:
        run = _add_run(paragraph, part, language, size=size, font=settings.CODE_FONT)
        run.font.color.rgb = color


def set_table_right_to_left(table):
    """Makes the first column the rightmost one."""
    table._tbl.tblPr.set("rtl", "1")


def _set_direction(paragraph, *, right_to_left: bool, alignment):
    paragraph._p.get_or_add_pPr().set("rtl", "1" if right_to_left else "0")
    paragraph.alignment = alignment


def _split_runs(text: str, spans: list[tuple[int, int]], inside: str, outside: str) -> list[tuple[str, str]]:
    parts = []
    end = 0
    for start, stop in spans:
        parts += [(text[end:start], outside), (text[start:stop], inside)]
        end = stop
    parts.append((text[end:], outside))
    return [(part, language) for part, language in parts if part]


def _add_run(paragraph, text: str, language: str, *, size: int, font: str):
    run = paragraph.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.name = font
    properties = run._r.get_or_add_rPr()
    properties.set("lang", language)
    # Hebrew letters take their font from the "complex script" entry. Consolas has no Hebrew.
    complex_script_font = properties.makeelement(qn("a:cs"), {"typeface": settings.TEXT_FONT})
    properties.find(qn("a:latin")).addnext(complex_script_font)
    return run
