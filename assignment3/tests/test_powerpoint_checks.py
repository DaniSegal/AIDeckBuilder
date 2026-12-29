import pytest
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Pt

from deck_machine.powerpoint_builder import save_deck
from deck_machine.powerpoint_checks import check_deck_file


@pytest.fixture
def deck(tmp_path, design_sample, sources):
    path = tmp_path / "sample.pptx"
    save_deck(design_sample, sources, path)
    return path


def paragraph_with(presentation, text: str):
    return next(
        paragraph
        for slide in presentation.slides
        for shape in slide.shapes if shape.has_text_frame
        for paragraph in shape.text_frame.paragraphs if text in paragraph.text
    )


def change_title(p): p.slides[0].shapes.title.text_frame.paragraphs[0].runs[0].text = "אחר"
def change_notes(p): p.slides[0].notes_slide.notes_text_frame.text = "אחר"
def push_shape_outside(p): p.slides[1].shapes[0].left = p.slide_width
def set_hebrew_left_to_right(p): paragraph_with(p, "כלי תכנון")._p.pPr.set("rtl", "0")
def set_code_right_to_left(p): paragraph_with(p, "@tool")._p.pPr.set("rtl", "1")
def change_code_font(p): paragraph_with(p, "def find_labs").runs[0].font.name = "Arial"
def shrink_text(p): paragraph_with(p, "כלי תכנון").runs[0].font.size = Pt(12)
def flip_table(p): next(s for s in p.slides[3].shapes if s.has_table).table._tbl.tblPr.set("rtl", "0")
def add_placeholder(p): paragraph_with(p, "כלי תכנון").runs[0].text = "TODO "


def test_a_freshly_built_deck_passes(deck, design_sample, sources):
    assert check_deck_file(deck, design_sample, sources) == (6, [])


@pytest.mark.parametrize(
    ("damage", "expected"),
    [
        (change_title, "title in the file does not match"),
        (change_notes, "speaker notes in the file do not match"),
        (push_shape_outside, "reaches outside the slide"),
        (set_hebrew_left_to_right, "not right-to-left"),
        (set_code_right_to_left, "code is set right-to-left"),
        (change_code_font, "code is not left-to-right in the Consolas font"),
        (shrink_text, "font is smaller than 18"),
        (add_placeholder, "placeholder text 'TODO'"),
        (flip_table, "does not read from right to left"),
    ],
)
def test_damage_to_the_saved_file_is_caught(deck, design_sample, damage, expected, sources):
    presentation = Presentation(deck)
    damage(presentation)
    presentation.save(deck)
    _, problems = check_deck_file(deck, design_sample, sources)
    assert any(expected in problem for problem in problems), problems


def test_a_missing_slide_is_caught(deck, design_sample, sources):
    longer = design_sample.model_copy(update={"slides": [*design_sample.slides, design_sample.slides[0]]})
    _, problems = check_deck_file(deck, longer, sources)
    assert "The file has 6 slides, the outline has 7" in problems


def test_a_damaged_file_is_reported(tmp_path, design_sample, sources):
    path = tmp_path / "broken.pptx"
    path.write_text("not a presentation")
    count, problems = check_deck_file(path, design_sample, sources)
    assert count == 0 and "cannot be opened" in problems[0]


def swap_table_cells(p):
    table = next(s for s in p.slides[3].shapes if s.has_table).table
    first, second = (table.cell(row, 1).text_frame.paragraphs[0].runs[0] for row in (2, 3))
    first.text, second.text = second.text, first.text


def delete_source_list(p):
    box = next(s for s in p.slides[5].shapes if s.has_text_frame and "Lab 1" in s.text_frame.text)
    box._element.getparent().remove(box._element)


def let_powerpoint_shrink_the_text(p):
    body = next(s for s in p.slides[1].shapes if s.has_text_frame and "כלי תכנון" in s.text_frame.text)
    properties = body.text_frame._txBody.bodyPr
    properties.append(properties.makeelement(qn("a:normAutofit"), {"fontScale": "40000"}))


def hide_slide(p): p.slides[1]._element.set("show", "0")


def use_a_text_font_for_the_result(p):
    run = paragraph_with(p, "['lab1'").runs[0]
    run.font.name, run.font.size = "Arial", Pt(18)


@pytest.mark.parametrize(
    "damage",
    [
        swap_table_cells, delete_source_list, let_powerpoint_shrink_the_text, hide_slide,
        use_a_text_font_for_the_result,
    ],
)
def test_quiet_damage_to_the_saved_file_is_caught(deck, design_sample, damage, sources):
    presentation = Presentation(deck)
    damage(presentation)
    presentation.save(deck)
    assert check_deck_file(deck, design_sample, sources)[1]


def test_a_deleted_slide_in_the_file_is_caught(deck, design_sample, sources):
    presentation = Presentation(deck)
    slide_list = presentation.slides._sldIdLst
    slide_list.remove(slide_list[2])
    presentation.save(deck)
    count, problems = check_deck_file(deck, design_sample, sources)
    assert count == 5 and "The file has 5 slides, the outline has 6" in problems
