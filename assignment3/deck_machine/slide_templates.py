"""How each type of slide looks."""

from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from deck_machine import settings
from deck_machine.slide_format import Slide, Source
from deck_machine.slide_texts import is_shown_as_code, list_callouts, list_shape_texts
from deck_machine.text_fit import choose_points_style, find_code_box_height, find_points_box
from deck_machine.text_direction import set_table_right_to_left, write_code, write_hebrew

TITLE_ONLY_LAYOUT = 5


def add_slide(presentation, content: Slide, sources: dict[str, Source], slide_numbers: dict[str, int]):
    slide = presentation.slides.add_slide(presentation.slide_layouts[TITLE_ONLY_LAYOUT])
    _paint_background(slide)
    texts = list_shape_texts(content, sources, slide_numbers)
    if content.type == "title":
        build_title_slide(slide, content, texts)
    else:
        _add_heading(slide, content, texts)
    if content.type == "explanation":
        build_explanation_slide(slide, content, texts)
    elif content.type == "code":
        build_code_slide(slide, texts)
    elif content.type == "table":
        build_table_slide(slide, content, texts)
    elif content.type == "diagram":
        build_diagram_slide(slide, content, texts)
    elif content.type == "sources":
        build_sources_slide(slide, content, sources, texts)
    _add_text(slide, "slide number", settings.SLIDE_NUMBER_BOX, texts["slide number"])
    _write_notes(slide, content.speaker_notes)


def build_title_slide(slide, content: Slide, texts):
    accent = settings.LEVEL_COLORS.get(content.level, settings.ACCENT_COLOR)
    stripe_left = settings.SLIDE_WIDTH_INCHES - settings.SIDE_STRIPE_WIDTH
    stripe = (stripe_left, 0, settings.SIDE_STRIPE_WIDTH, settings.SLIDE_HEIGHT_INCHES)
    _add_rectangle(slide, stripe, accent)
    if content.level:
        _add_level_tag(slide, content.level, settings.OPENING_LEVEL_TAG_CORNER, texts)
    title = slide.shapes.title
    _place(title, settings.OPENING_TITLE_BOX)
    _write_title(title, content.title, settings.OPENING_TITLE_SIZE, MSO_ANCHOR.BOTTOM)
    _add_rectangle(slide, settings.OPENING_UNDERLINE_BOX, accent)
    if content.points:
        _add_text(slide, "subtitle", settings.SUBTITLE_BOX, texts["subtitle"], size=settings.TEXT_SIZE)


def build_explanation_slide(slide, content: Slide, texts):
    callouts = list_callouts(content)
    callouts_top = settings.CALLOUTS_BOTTOM - settings.CALLOUT_STEP * len(callouts)
    points_box = find_points_box(len(callouts))
    size, spacing = choose_points_style(texts["points"], points_box)
    _add_bullets(slide, points_box, texts["points"], size=size, spacing=spacing)
    for index, (name, _) in enumerate(callouts):
        color = settings.LEVEL_COLORS[2] if name == "limitation" else settings.ACCENT_COLOR
        _add_callout(slide, name, callouts_top + settings.CALLOUT_STEP * index, texts[name][0], color)


def build_code_slide(slide, texts):
    code_box = (*settings.CODE_BOX[:3], find_code_box_height(len(texts["code"])))
    _add_code_panel(slide, "code", code_box, texts["code"], settings.CODE_SIZE)
    for name, box in (("input label", settings.CODE_INPUT_LABEL_BOX), ("result label", settings.EXPECTED_RESULT_LABEL_BOX)):
        _add_text(slide, name, box, texts[name], bold=True)
    _add_side_panel(slide, "code_input", settings.CODE_INPUT_BOX, texts["code_input"])
    _add_side_panel(slide, "expected_result", settings.EXPECTED_RESULT_BOX, texts["expected_result"])
    _add_text(slide, "code note", settings.CODE_NOTE_BOX, texts["code note"])


def build_table_slide(slide, content: Slide, texts):
    row_count = len(content.table_rows) + 1
    column_count = len(content.table_header)
    left, top = settings.TABLE_CORNER
    frame = slide.shapes.add_table(
        row_count, column_count, Inches(left), Inches(top),
        Inches(settings.TABLE_WIDTH), Inches(settings.TABLE_ROW_HEIGHT * row_count),
    )
    frame.name = "table"
    set_table_right_to_left(frame.table)
    for index, text in enumerate(texts["table"]):
        row_number, column_number = divmod(index, column_count)
        _fill_cell(frame.table.cell(row_number, column_number), text, row_number)


def build_diagram_slide(slide, content: Slide, texts):
    """Boxes in reading order, so the first one is on the right."""
    count = len(content.boxes)
    area_left, top, area_width, height = settings.DIAGRAM_BOXES_AREA
    box_width = settings.diagram_box_width(count)
    right = area_left + area_width
    for number in range(1, count + 1):
        _add_diagram_box(slide, f"box {number}", (right - box_width, top, box_width, height), texts[f"box {number}"][0])
        right -= box_width
        if number < count:
            arrow_left = right - settings.DIAGRAM_ARROW_GAP - settings.DIAGRAM_ARROW_WIDTH
            arrow_top = top + (height - settings.DIAGRAM_ARROW_HEIGHT) / 2
            arrow = (arrow_left, arrow_top, settings.DIAGRAM_ARROW_WIDTH, settings.DIAGRAM_ARROW_HEIGHT)
            _add_rectangle(slide, arrow, settings.ACCENT_COLOR, shape=MSO_SHAPE.LEFT_ARROW)
            right = arrow_left - settings.DIAGRAM_ARROW_GAP
    if content.points:
        _add_bullets(slide, settings.DIAGRAM_POINTS_BOX, texts["points"])


def build_sources_slide(slide, content: Slide, sources: dict[str, Source], texts):
    box = _add_text_box(slide, "sources", settings.SOURCES_BOX)
    frame = box.text_frame
    lines = iter(texts["sources"])
    for index, source_id in enumerate(content.source_ids):
        title = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        write_hebrew(title, next(lines), size=settings.SMALL_TEXT_SIZE, color=settings.TEXT_COLOR, bold=True)
        title.space_before = Pt(8)
        address = frame.add_paragraph()
        write_code(
            address, next(lines), size=settings.SMALL_CODE_SIZE,
            color=settings.ACCENT_COLOR, alignment=PP_ALIGN.RIGHT,
        )
        address.runs[0].hyperlink.address = sources[source_id].url


def _paint_background(slide):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = settings.BACKGROUND_COLOR


def _add_heading(slide, content: Slide, texts):
    title = slide.shapes.title
    _place(title, settings.HEADING_TITLE_BOX)
    _write_title(title, content.title, settings.TITLE_SIZE, MSO_ANCHOR.MIDDLE)
    _add_rectangle(slide, settings.HEADING_UNDERLINE_BOX, settings.ACCENT_COLOR)
    if content.level:
        _add_level_tag(slide, content.level, settings.HEADING_LEVEL_TAG_CORNER, texts)


def _write_title(title, text: str, size: int, anchor):
    frame = title.text_frame
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = anchor
    write_hebrew(frame.paragraphs[0], text, size=size, color=settings.TITLE_COLOR, bold=True)


def _write_notes(slide, notes: str):
    paragraph = slide.notes_slide.notes_text_frame.paragraphs[0]
    write_hebrew(paragraph, notes, size=settings.SMALL_TEXT_SIZE)


def _add_level_tag(slide, level: int, corner, texts):
    tag = _add_rectangle(
        slide, (*corner, *settings.LEVEL_TAG_SIZE), settings.LEVEL_COLORS[level], shape=MSO_SHAPE.ROUNDED_RECTANGLE
    )
    tag.name = "level tag"
    frame = tag.text_frame
    frame.margin_top = frame.margin_bottom = 0
    write_hebrew(
        frame.paragraphs[0], texts["level tag"][0], size=settings.SMALL_TEXT_SIZE,
        color=settings.WHITE_COLOR, bold=True, alignment=PP_ALIGN.CENTER,
    )


def _add_callout(slide, name: str, top: float, text: str, color):
    left, _, width, _ = settings.POINTS_BOX
    panel = _add_rectangle(slide, (left, top, width, settings.CALLOUT_HEIGHT), settings.PANEL_COLOR)
    panel.name = name
    stripe = (left + width - settings.CALLOUT_STRIPE_WIDTH, top, settings.CALLOUT_STRIPE_WIDTH, settings.CALLOUT_HEIGHT)
    _add_rectangle(slide, stripe, color)
    frame = panel.text_frame
    frame.word_wrap = True
    frame.margin_right = Inches(settings.CALLOUT_TEXT_MARGIN)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    write_hebrew(frame.paragraphs[0], text, size=settings.SMALL_TEXT_SIZE, color=settings.TEXT_COLOR)


def _add_code_panel(slide, name: str, box, lines: list[str], size: int):
    panel = _add_rectangle(slide, box, settings.CODE_BACKGROUND_COLOR)
    panel.name = name
    frame = panel.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.margin_left = frame.margin_right = Inches(settings.CODE_MARGIN)
    frame.margin_top = frame.margin_bottom = Inches(settings.TEXT_MARGIN)
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        write_code(paragraph, line, size=size, color=settings.CODE_TEXT_COLOR)


def _add_side_panel(slide, name: str, box, lines: list[str]):
    """Input and result panels: program text is shown like code, Hebrew text like a sentence."""
    if is_shown_as_code(name, "\n".join(lines)):
        _add_code_panel(slide, name, box, lines, settings.SMALL_CODE_SIZE)
        return
    panel = _add_rectangle(slide, box, settings.PANEL_COLOR)
    panel.name = name
    frame = panel.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.TOP
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        write_hebrew(paragraph, line, size=settings.SMALL_TEXT_SIZE, color=settings.TEXT_COLOR)


def _fill_cell(cell, text: str, row_number: int):
    is_header = row_number == 0
    cell.fill.solid()
    if is_header:
        cell.fill.fore_color.rgb = settings.TITLE_COLOR
    else:
        cell.fill.fore_color.rgb = settings.PANEL_COLOR if row_number % 2 == 0 else settings.WHITE_COLOR
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    color = settings.WHITE_COLOR if is_header else settings.TEXT_COLOR
    write_hebrew(cell.text_frame.paragraphs[0], text, size=settings.SMALL_TEXT_SIZE, color=color, bold=is_header)


def _add_diagram_box(slide, name: str, box, text: str):
    rectangle = _add_rectangle(slide, box, settings.PANEL_COLOR, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rectangle.name = name
    rectangle.line.fill.solid()
    rectangle.line.color.rgb = settings.TITLE_COLOR
    frame = rectangle.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Inches(settings.DIAGRAM_BOX_MARGIN)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    write_hebrew(
        frame.paragraphs[0], text, size=settings.SMALL_TEXT_SIZE,
        color=settings.TITLE_COLOR, alignment=PP_ALIGN.CENTER,
    )


def _add_bullets(
    slide, box, points: list[str], *, size: int = settings.TEXT_SIZE,
    spacing: int = settings.SPACE_BETWEEN_LINES_POINTS,
):
    text_box = _add_text(slide, "points", box, points, size=size)
    for paragraph in text_box.text_frame.paragraphs:
        paragraph.space_after = Pt(spacing)
        _add_bullet(paragraph)


def _add_text(slide, name: str, box, lines: list[str], *, size: int = settings.SMALL_TEXT_SIZE, bold: bool = False):
    text_box = _add_text_box(slide, name, box)
    frame = text_box.text_frame
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        write_hebrew(paragraph, line, size=size, color=settings.TEXT_COLOR, bold=bold)
        paragraph.space_after = Pt(settings.SPACE_BETWEEN_LINES_POINTS)
    return text_box


def _add_text_box(slide, name: str, box):
    text_box = slide.shapes.add_textbox(*map(Inches, box))
    text_box.name = name
    text_box.text_frame.word_wrap = True
    return text_box


def _add_bullet(paragraph):
    properties = paragraph._p.get_or_add_pPr()
    indent = Inches(settings.BULLET_INDENT_INCHES)
    # In a right-to-left paragraph PowerPoint reads marL as the margin on the right.
    properties.set("marL", str(indent))
    properties.set("indent", str(-indent))
    bullet = properties.makeelement(qn("a:buChar"), {"char": "▪"})
    properties.append(bullet)


def _add_rectangle(slide, box, color, *, shape=MSO_SHAPE.RECTANGLE):
    rectangle = slide.shapes.add_shape(shape, *map(Inches, box))
    rectangle.fill.solid()
    rectangle.fill.fore_color.rgb = color
    rectangle.line.fill.background()
    rectangle.shadow.inherit = False
    return rectangle


def _place(shape, box):
    shape.left, shape.top, shape.width, shape.height = map(Inches, box)
