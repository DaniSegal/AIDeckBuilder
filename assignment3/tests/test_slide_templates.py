from pptx import Presentation
from pptx.enum.text import PP_ALIGN

from deck_machine.slide_templates import add_slide
from deck_machine.slide_texts import shorten_address


def build(design_sample, sources):
    presentation = Presentation()
    numbers = {slide.id: number for number, slide in enumerate(design_sample.slides, start=1)}
    for content in design_sample.slides:
        add_slide(presentation, content, sources, numbers)
    return dict(zip((slide.type for slide in design_sample.slides), presentation.slides))


def test_the_table_reads_from_right_to_left(design_sample, sources):
    slide = build(design_sample, sources)["table"]
    table = next(shape.table for shape in slide.shapes if shape.has_table)
    assert table._tbl.tblPr.get("rtl") == "1"
    assert table.cell(0, 0).text == "רמה"


def test_the_first_diagram_box_is_the_rightmost(design_sample, sources):
    slide = build(design_sample, sources)["diagram"]
    boxes = {shape.text_frame.text: shape.left for shape in slide.shapes if shape.has_text_frame}
    assert boxes["brief"] > boxes["outline.json"] > boxes["PowerPoint"]


def test_a_source_links_to_its_full_address(design_sample, sources):
    slide = build(design_sample, sources)["sources"]
    links = [
        run.hyperlink.address
        for shape in slide.shapes if shape.has_text_frame
        for paragraph in shape.text_frame.paragraphs
        for run in paragraph.runs if run.hyperlink.address
    ]
    assert sources["lab1"].url in links


def test_the_shown_address_shortens_only_the_commit_number(sources):
    shown = shorten_address(sources["lab1"].url)
    assert shown == "github.com/ed-donner/agents/blob/f940128/4_langchain_langgraph/1_lab1.ipynb"


def test_diagram_labels_are_centered(design_sample, sources):
    slide = build(design_sample, sources)["diagram"]
    label = next(s for s in slide.shapes if s.has_text_frame and s.text_frame.text == "brief")
    assert label.text_frame.paragraphs[0].alignment == PP_ALIGN.CENTER


def test_a_wrapped_point_lines_up_with_its_first_line(design_sample, sources):
    """PowerPoint reads the indent of a right-to-left bullet from marL, not from marR."""
    slide = build(design_sample, sources)["explanation"]
    point = next(s for s in slide.shapes if s.has_text_frame and "כלי תכנון" in s.text_frame.text)
    assert int(point.text_frame.paragraphs[0]._p.pPr.get("marL", 0)) > 0
