import math
from pathlib import Path

import pytest
from conftest import find_slide
from PIL import ImageFont


from deck_machine import settings
from deck_machine.outline_checks import check_level_coverage, check_outline, check_slides
from deck_machine.slide_format import Outline

ARIAL = Path("C:/Windows/Fonts/arial.ttf")


def problems_of(outline: dict, sources) -> str:
    return "\n".join(check_outline(Outline.model_validate(outline), set(sources)))


def test_the_full_test_outline_has_no_problems(full_outline, sources):
    assert problems_of(full_outline, sources) == ""


def test_the_design_sample_passes_the_slide_rules_but_is_too_short(design_sample, sources):
    assert check_slides(design_sample, set(sources)) == []
    assert any("6 slides" in p for p in check_outline(design_sample, set(sources)))


def test_a_missing_level_is_reported_part_by_part(full_outline, sources):
    full_outline["slides"] = [s for s in full_outline["slides"] if s.get("level") != 3]
    problems = problems_of(full_outline, sources)
    assert "Level 3 (סוכן) has 0 content slides" in problems
    for part in ("'api_names'", "code slide", "'limitation'", "'use_case'"):
        assert part in problems


def test_a_chapter_slide_does_not_count_as_level_content(full_outline, sources):
    full_outline["slides"].remove(find_slide(full_outline, "level1_model"))
    full_outline["slides"].remove(find_slide(full_outline, "level1_flow"))
    assert "Level 1 (אבני בניין) has 2 content slides" in problems_of(full_outline, sources)


def test_level_1_needs_a_code_slide_that_binds_tools_to_a_model(full_outline, sources):
    find_slide(full_outline, "level1_model")["code"] = "print(question)"
    assert "missing a code slide that calls ChatOpenAI and bind_tools" in problems_of(full_outline, sources)


@pytest.mark.parametrize(
    ("slide_id", "field", "value", "expected"),
    [
        ("goals", "source_ids", ["nowhere"], "unknown source id 'nowhere'"),
        ("goals", "speaker_notes", "קצר מדי", "speaker notes have 2 words"),
        ("goals", "points", ["TODO"], "placeholder text 'TODO'"),
        ("goals", "points", ["א"] * 6, "too many points"),
        ("goals", "points", ["א" * 81], "a point is too long"),
        ("goals", "title", "שורה\nשנייה", "title must be a single line"),
        ("level1_code", "code", "def broken(:", "code is not valid Python: line 1"),
        ("level1_code", "code", "x = 1\n" * 17, "code has 17 lines"),
        ("level2_code", "depends_on", "level4_code", "not the id of an earlier code slide"),
        ("comparison", "table_rows", [["רק תא אחד"]] * 4, "every table row needs 4 cells"),
        ("architecture", "boxes", ["create_deep_agent"] * 5, "a word in a diagram of 5 boxes"),
        ("goals", "id", "opening", "Slide id 'opening' is used 2 times"),
        ("creation_process", "topic", "summary", "topic 'creation_process'"),
        ("goals", "topic", "summary", "topic 'goals'"),
        ("architecture", "topic", "summary", "topic 'architecture'"),
    ],
)
def test_one_broken_field_is_caught(full_outline, sources, slide_id, field, value, expected):
    find_slide(full_outline, slide_id)[field] = value
    assert expected in problems_of(full_outline, sources)


def test_all_problems_are_returned_together(full_outline, sources):
    find_slide(full_outline, "goals")["source_ids"] = ["nowhere"]
    find_slide(full_outline, "level1_code")["code"] = "("
    full_outline["slides"] = full_outline["slides"][:19]
    problems = problems_of(full_outline, sources)
    assert "unknown source" in problems
    assert "not valid Python" in problems
    assert "19 slides" in problems
    assert "missing a sources slide" in problems


def test_a_used_source_must_be_listed_on_a_sources_slide(full_outline, sources):
    find_slide(full_outline, "sources_2")["source_ids"].remove("docs_tools")
    assert "Sources used but not listed on a sources slide: docs_tools." in problems_of(full_outline, sources)


def test_a_sources_slide_does_not_count_as_level_content(full_outline, sources):
    full_outline["slides"].remove(find_slide(full_outline, "level1_model"))
    slide = find_slide(full_outline, "level1_flow")
    del slide["boxes"]
    slide["type"] = "sources"
    assert "Level 1 (אבני בניין) has 2 content slides" in problems_of(full_outline, sources)


def test_notes_made_only_of_web_addresses_are_rejected(full_outline, sources):
    find_slide(full_outline, "goals")["speaker_notes"] = "https://docs.langchain.com/x " * 25
    assert "Slide 2 ('goals')" in problems_of(full_outline, sources)


@pytest.mark.parametrize(
    ("slide_id", "field", "value"),
    [
        ("level4_mechanism", "limitation", "הסוכן מנהל todo list בכלי write_todos"),
        ("level1_code", "code", 'messages = [("placeholder", "{history}")]'),
        ("level1_code", "code", "print(f'{{x}}')"),
    ],
)
def test_real_technical_terms_are_not_placeholders(full_outline, sources, slide_id, field, value):
    find_slide(full_outline, slide_id)[field] = value
    # Replaced code may ignore the slide's input, which is a different rule.
    assert "placeholder" not in problems_of(full_outline, sources).replace('("placeholder"', "")


@pytest.mark.parametrize("character",["\u202e", "\u2067", "\uffff"])
def test_invisible_characters_that_break_the_text_are_rejected(full_outline, sources, character):
    find_slide(full_outline, "goals")["title"] = f"מטרות {character}abc"
    assert "Slide 2 ('goals')" in problems_of(full_outline, sources)


@pytest.mark.skipif(not ARIAL.exists(), reason="needs the Arial font file")
@pytest.mark.parametrize(
    ("slide_id", "field", "line", "count", "size", "width_inches", "lines_that_fit"),
    [
        ("level4_mechanism", "points", ("שמששתש " * 10)[:70], 5, settings.TEXT_SIZE, 11.57, 5),
        ("level1_code", "expected_result", ("משתמשים " * 4)[:30], 7, settings.SMALL_TEXT_SIZE, 3.6, 8),
        ("level1_code", "code_input", ("משתמשים " * 4)[:30], 3, settings.SMALL_TEXT_SIZE, 3.6, 4),
    ],
)
def test_text_that_cannot_fit_is_rejected(
    full_outline, sources, slide_id, field, line, count, size, width_inches, lines_that_fit
):
    """Room measured in PowerPoint. Every line here obeys the character limit but wraps."""
    line_width = ImageFont.truetype(str(ARIAL), size).getlength(line) / 72
    needed = count * math.ceil(line_width / width_inches)
    assert needed > lines_that_fit
    find_slide(full_outline, slide_id)[field] = [line] * count if field == "points" else "\n".join([line] * count)
    assert field.split("_")[0].rstrip("s") in problems_of(full_outline, sources)


def test_a_comparison_table_may_use_check_marks(full_outline, sources):
    for row, mark in zip(find_slide(full_outline, "comparison")["table_rows"], "✓✗✓-"):
        row[2] = mark
    assert problems_of(full_outline, sources) == ""


def test_levels_one_and_two_need_a_measured_example(full_outline):
    for slide in full_outline["slides"]:
        if slide["type"] == "code":
            slide["result_kind"] = "illustration"
    outline = Outline.model_validate(full_outline)
    problems = [p for p in check_level_coverage(outline) if "measured code example" in p]
    assert [p.split()[1] for p in problems] == ["1", "2"]
