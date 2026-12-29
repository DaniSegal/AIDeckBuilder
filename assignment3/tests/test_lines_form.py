"""code, code_input and expected_result may be lists of lines. The deck is the same as with text."""

import json

from conftest import find_slide
from pptx import Presentation

from deck_machine.powerpoint_builder import build_deck
from deck_machine.slide_format import FIELDS_WRITTEN_AS_LINES


def write_lines_form(outline: dict) -> str:
    for slide in outline["slides"]:
        for name in FIELDS_WRITTEN_AS_LINES:
            if name in slide:
                slide[name] = slide[name].split("\n")
    return json.dumps(outline, ensure_ascii=False, indent=1)


def read_slide_contents(workspace, result) -> list[str]:
    presentation = Presentation(workspace / result.file_path)
    return [slide._element.xml + slide.notes_slide._element.xml for slide in presentation.slides]


def test_the_list_form_and_the_text_form_give_identical_decks(workspace, full_outline):
    as_text = build_deck("outline.json", "deck.pptx", workspace)
    (workspace / "outline.json").write_text(write_lines_form(full_outline), encoding="utf-8")
    as_lines = build_deck("outline.json", "deck.pptx", workspace)
    assert as_text.status == as_lines.status == "success"
    assert read_slide_contents(workspace, as_lines) == read_slide_contents(workspace, as_text)


def test_a_list_item_must_be_one_line(workspace, full_outline):
    find_slide(full_outline, "level1_code")["code_input"] = ['course = "python"\nx = 1']
    (workspace / "outline.json").write_text(json.dumps(full_outline), encoding="utf-8")
    [problem] = build_deck("outline.json", "deck.pptx", workspace).problems
    assert "'level1_code'): code_input: item 1 of the list holds a line break" in problem


def test_an_empty_list_is_an_empty_field(workspace, full_outline):
    find_slide(full_outline, "level3_code")["expected_result"] = []
    (workspace / "outline.json").write_text(json.dumps(full_outline), encoding="utf-8")
    [problem] = build_deck("outline.json", "deck.pptx", workspace).problems
    assert "expected_result is empty" in problem
