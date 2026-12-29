"""Is the finished file correct? Everything here is read back from the saved file."""

from pathlib import Path

from pptx import Presentation
from pptx.enum.text import PP_ALIGN

from deck_machine import settings
from deck_machine.outline_checks import find_placeholder
from deck_machine.slide_format import Outline, Slide, Source
from deck_machine.slide_texts import is_shown_as_code, list_shape_texts
from deck_machine.text_direction import contains_hebrew

CODE_SHAPE_NAMES = ("code", "code_input", "expected_result")


def check_deck_file(file_path: Path, outline: Outline, sources: dict[str, Source]) -> tuple[int, list[str]]:
    """Returns the number of slides in the file and every problem found."""
    try:
        presentation = Presentation(file_path)
    except Exception:  # a damaged file can fail in many different ways
        return 0, [f"The file {Path(file_path).name} cannot be opened; it is damaged or not a PowerPoint file"]
    slide_count = len(presentation.slides)
    problems = []
    if slide_count != len(outline.slides):
        problems.append(f"The file has {slide_count} slides, the outline has {len(outline.slides)}")
    size = (presentation.slide_width, presentation.slide_height)
    numbers = {content.id: number for number, content in enumerate(outline.slides, start=1)}
    for number, (slide, content) in enumerate(zip(presentation.slides, outline.slides), start=1):
        found = [
            *_check_visibility(slide),
            *_check_title_and_notes(slide, content),
            *_check_shape_texts(slide, list_shape_texts(content, sources, numbers)),
            *_check_source_links(slide, content, sources),
            *_check_bounds(slide, *size),
            *_check_paragraphs(slide),
            *_check_code_shapes(slide, content),
            *_check_tables(slide),
        ]
        problems += [f"Slide {number} ('{content.id}'): {problem}" for problem in found]
    return slide_count, problems


def _check_visibility(slide) -> list[str]:
    problems = []
    if slide._element.get("show") == "0":
        problems.append("the slide is hidden")
    if slide._element.xpath(".//a:normAutofit"):
        problems.append("PowerPoint is allowed to shrink the text (autofit)")
    return problems


def _check_title_and_notes(slide, content: Slide) -> list[str]:
    problems = []
    title = slide.shapes.title
    if title is None or title.text_frame.text != content.title:
        problems.append("the title in the file does not match the outline")
    notes = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
    if notes is None or notes.text != content.speaker_notes:
        problems.append("the speaker notes in the file do not match the outline")
    elif any(
        contains_hebrew(p.text) and not _is_aligned_right_to_left(p, PP_ALIGN.RIGHT) for p in notes.paragraphs
    ):
        problems.append("the speaker notes are not right-to-left and aligned right")
    return problems


def _check_shape_texts(slide, expected: dict[str, list[str]]) -> list[str]:
    """Every named shape must hold exactly its own text, and no other shape may hold text."""
    shapes = {shape.name: shape for shape in slide.shapes}
    problems = []
    for name, lines in expected.items():
        if name not in shapes:
            problems.append(f"the {name} is missing from the slide")
        elif _read_lines(shapes[name]) != lines:
            problems.append(f"the text of the {name} does not match the outline")
    title = slide.shapes.title
    for shape in slide.shapes:
        is_known = shape.name in expected or (title is not None and shape.shape_id == title.shape_id)
        if not is_known and any(_read_lines(shape)):
            problems.append(f"unexpected text in shape '{shape.name}'")
    return problems


def _read_lines(shape) -> list[str]:
    if shape.has_table:
        return [cell.text_frame.text for cell in shape.table.iter_cells()]
    if shape.has_text_frame:
        return [paragraph.text for paragraph in shape.text_frame.paragraphs]
    return []


def _check_source_links(slide, content: Slide, sources: dict[str, Source]) -> list[str]:
    if content.type != "sources":
        return []
    links = [
        run.hyperlink.address
        for paragraph in _list_paragraphs(slide)
        for run in paragraph.runs
        if run.hyperlink.address
    ]
    if links == [sources[source_id].url for source_id in content.source_ids]:
        return []
    return ["the source links do not match the source list"]


def _check_bounds(slide, slide_width: int, slide_height: int) -> list[str]:
    problems = []
    for shape in slide.shapes:
        width, height = shape.width, shape.height
        if shape.has_table:
            width = max(width, sum(column.width for column in shape.table.columns))
            height = max(height, sum(row.height for row in shape.table.rows))
        if shape.left < 0 or shape.top < 0 or shape.left + width > slide_width or shape.top + height > slide_height:
            problems.append(f"shape '{shape.name}' reaches outside the slide")
    return problems


def _check_paragraphs(slide) -> list[str]:
    problems = []
    for shape in slide.shapes:
        may_be_centered = shape.name == "level tag" or shape.name.startswith("box ")
        hebrew_alignment = PP_ALIGN.CENTER if may_be_centered else PP_ALIGN.RIGHT
        for paragraph in _list_shape_paragraphs(shape):
            problems += _check_paragraph(paragraph, hebrew_alignment)
        problems += _check_placeholders(shape)
    return problems


def _check_placeholders(shape) -> list[str]:
    """Reads the same units as the outline check: a whole input or result, otherwise each line."""
    if shape.has_text_frame and shape.name in ("code", "code_input", "expected_result"):
        texts = [shape.text_frame.text]
    else:
        texts = [paragraph.text for paragraph in _list_shape_paragraphs(shape)]
    problems = []
    for text in texts:
        # The addresses on a sources slide are not sentences.
        is_code = shape.name == "sources" or is_shown_as_code(shape.name, text)
        if placeholder := find_placeholder(text, is_code=is_code):
            problems.append(f"placeholder text '{placeholder}' in '{text[:30]}'")
    return problems


def _check_paragraph(paragraph, hebrew_alignment) -> list[str]:
    text = paragraph.text
    if not text.strip():
        return []
    problems = []
    where = f"'{text[:30]}'"
    is_code = _is_monospace(paragraph)
    if is_code and _is_right_to_left(paragraph):
        problems.append(f"code is set right-to-left: {where}")
    if not is_code and contains_hebrew(text) and not _is_aligned_right_to_left(paragraph, hebrew_alignment):
        side = "centered" if hebrew_alignment == PP_ALIGN.CENTER else "aligned right"
        problems.append(f"Hebrew text is not right-to-left and {side}: {where}")
    minimum = settings.MINIMUM_CODE_SIZE if is_code else settings.MINIMUM_TEXT_SIZE
    if any(run.font.size is None or run.font.size.pt < minimum for run in paragraph.runs):
        problems.append(f"font is smaller than {minimum} or has no size: {where}")
    return problems


def _check_code_shapes(slide, content: Slide) -> list[str]:
    """Program text is left-to-right in the code font. A Hebrew input or result is a sentence."""
    if content.type != "code":
        return []
    problems = []
    for shape in slide.shapes:
        if shape.name not in CODE_SHAPE_NAMES or not shape.has_text_frame:
            continue
        paragraphs = [p for p in shape.text_frame.paragraphs if p.text]
        if shape.name != "code" and contains_hebrew(shape.text_frame.text):
            correct = all(
                not _is_monospace(p) and _is_aligned_right_to_left(p, PP_ALIGN.RIGHT) for p in paragraphs
            )
            if not correct:
                problems.append(f"the Hebrew {shape.name} is not right-to-left in the {settings.TEXT_FONT} font")
        elif not all(
            _is_monospace(p) and not _is_right_to_left(p) and p.alignment == PP_ALIGN.LEFT for p in paragraphs
        ):
            problems.append(f"the {shape.name} is not left-to-right in the {settings.CODE_FONT} font")
    return problems


def _check_tables(slide) -> list[str]:
    return [
        f"table '{shape.name}' does not read from right to left"
        for shape in slide.shapes
        if shape.has_table and shape.table._tbl.tblPr.get("rtl") != "1"
    ]


def _list_paragraphs(slide):
    for shape in slide.shapes:
        yield from _list_shape_paragraphs(shape)


def _list_shape_paragraphs(shape):
    if shape.has_text_frame:
        yield from shape.text_frame.paragraphs
    elif shape.has_table:
        for cell in shape.table.iter_cells():
            yield from cell.text_frame.paragraphs


def _is_monospace(paragraph) -> bool:
    return bool(paragraph.runs) and all(run.font.name == settings.CODE_FONT for run in paragraph.runs)


def _is_right_to_left(paragraph) -> bool:
    properties = paragraph._p.pPr
    return properties is not None and properties.get("rtl") == "1"


def _is_aligned_right_to_left(paragraph, alignment) -> bool:
    return _is_right_to_left(paragraph) and paragraph.alignment == alignment
