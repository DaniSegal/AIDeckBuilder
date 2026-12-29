import json

import pytest
from conftest import find_slide

from deck_machine import settings
from deck_machine.slide_format import parse_outline, read_sources


def problems_of(outline: dict) -> str:
    with pytest.raises(ValueError) as error:
        parse_outline(json.dumps(outline))
    return "\n".join(error.value.args)


def test_the_full_test_outline_is_accepted(full_outline):
    assert len(parse_outline(json.dumps(full_outline)).slides) == 22


def test_every_missing_field_is_reported_with_its_slide(full_outline):
    del find_slide(full_outline, "level1_code")["expected_result"]
    del find_slide(full_outline, "level2_code")["depends_on"]
    del find_slide(full_outline, "goals")["speaker_notes"]
    problems = problems_of(full_outline)
    assert "'level1_code'): missing field 'expected_result'" in problems
    assert "'level2_code'): missing field 'depends_on'" in problems
    assert "Slide 2 ('goals'): speaker_notes: Field required" in problems


def test_a_field_of_another_slide_type_is_rejected(full_outline):
    find_slide(full_outline, "goals")["code"] = "print(1)"
    assert "field 'code' is not allowed on an explanation slide" in problems_of(full_outline)


def test_a_slide_needs_a_level_or_a_topic_but_not_both(full_outline):
    find_slide(full_outline, "goals")["level"] = 1
    assert "exactly one of 'level' or 'topic'" in problems_of(full_outline)


def test_broken_json_says_where():
    with pytest.raises(ValueError, match="line 2"):
        parse_outline('{"slides": [\n,]}')


def test_every_approved_source_has_a_web_address_and_a_checked_date():
    sources = read_sources(settings.WORKSPACE_FOLDER / settings.SOURCES_FILE_NAME)
    assert {"lab1", "lab2", "lab3", "lab4", "slide_kit", "fleet_skill"} <= set(sources)
    assert all(source.url.startswith("https://") and source.checked_date for source in sources.values())
