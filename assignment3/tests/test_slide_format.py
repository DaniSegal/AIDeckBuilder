import json

import pytest
from conftest import find_slide

from deck_machine import settings
from deck_machine.outline_checks import read_outline
from deck_machine.slide_format import read_slides, read_sources


def problems_of(outline: dict) -> str:
    sources = read_sources(settings.WORKSPACE_FOLDER / settings.SOURCES_FILE_NAME)
    return "\n".join(read_outline(json.dumps(outline), set(sources))[2])


def test_the_full_test_outline_is_accepted(full_outline):
    reading = read_slides(json.dumps(full_outline))
    assert reading.is_complete and reading.slide_count == 22 and problems_of(full_outline) == ""


@pytest.mark.parametrize("field", ["code_input", "expected_result"])
def test_an_empty_field_says_what_to_write_and_hides_nothing(full_outline, field):
    slide = find_slide(full_outline, "level1_code")
    slide[field], slide["speaker_notes"], slide["code"] = "", "קצר", "x = 1\n" * 17
    problems = problems_of(full_outline)
    assert f"{field} is empty: write " in problems
    assert "code has 17 lines, limit 16 (and 62 characters per line)" in problems
    assert "speaker notes have 1 words" in problems and "content slides" not in problems


def test_a_value_of_a_wrong_type_hides_nothing_else_on_the_slide(full_outline):
    slide = find_slide(full_outline, "goals")
    slide["points"], slide["speaker_notes"] = "one point", "קצר"
    problems = problems_of(full_outline)
    assert "'goals'): points: Input should be a valid list" in problems
    assert "speaker notes have 1 words" in problems


def test_a_slide_that_cannot_be_read_is_not_also_called_missing(full_outline):
    find_slide(full_outline, "level1_flow")["type"] = "picture"
    problems = problems_of(full_outline)
    assert "'level1_flow'): type: " in problems and "content slides" not in problems


def test_every_missing_field_is_reported_with_its_slide(full_outline):
    del find_slide(full_outline, "level1_code")["expected_result"]
    del find_slide(full_outline, "level2_code")["depends_on"]
    del find_slide(full_outline, "goals")["speaker_notes"]
    problems = problems_of(full_outline)
    assert "'level1_code'): missing field 'expected_result'" in problems
    assert "'level2_code'): missing field 'depends_on'" in problems
    assert "Slide 2 ('goals'): missing field 'speaker_notes'" in problems


def test_a_field_of_another_slide_type_is_rejected(full_outline):
    find_slide(full_outline, "goals")["code"] = "print(1)"
    assert "field 'code' is not allowed on an explanation slide" in problems_of(full_outline)


def test_a_slide_needs_a_level_or_a_topic_but_not_both(full_outline):
    find_slide(full_outline, "goals")["level"] = 1
    assert "exactly one of 'level' or 'topic'" in problems_of(full_outline)


def test_broken_json_says_where():
    with pytest.raises(ValueError, match="line 2"):
        read_slides('{"slides": [\n,]}')


def test_every_approved_source_has_a_web_address_and_a_checked_date():
    sources = read_sources(settings.WORKSPACE_FOLDER / settings.SOURCES_FILE_NAME)
    assert {"lab1", "lab2", "lab3", "lab4", "slide_kit", "fleet_skill"} <= set(sources)
    assert all(source.url.startswith("https://") and source.checked_date for source in sources.values())
