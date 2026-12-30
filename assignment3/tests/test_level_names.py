import pytest
from conftest import find_slide

from deck_machine.level_names import check_level_names
from deck_machine.slide_format import Outline


def problems_of(outline: dict) -> list[str]:
    return check_level_names(Outline.model_validate(outline))


def test_the_full_test_outline_names_every_mechanism(full_outline):
    assert problems_of(full_outline) == []


@pytest.mark.parametrize(("slide_id", "index", "text", "expected"), [
    ("level2_mechanism", 1, "קשת רגילה קובעת את הצעד הבא", "does not explain add_edge"),
    ("level2_mechanism", 2, "קשת מותנית מנתבת", "does not explain add_conditional_edges"),
    ("level3_mechanism", 3, "Middleware מוסיף לוגיקה", "does not explain ModelCallLimitMiddleware or InMemorySaver"),
    ("level4_mechanism", 3, "הכלי write_tasks והמשתנה my_task", "does not explain task"),
])
def test_a_mechanism_that_no_point_names_is_reported(full_outline, slide_id, index, text, expected):
    find_slide(full_outline, slide_id)["points"][index] = text
    [problem] = problems_of(full_outline)
    assert expected in problem


def test_level_3_must_list_the_name_in_api_names_too(full_outline):
    find_slide(full_outline, "level3_mechanism")["api_names"] = ["create_agent", "Middleware"]
    [problem] = problems_of(full_outline)
    assert "add ModelCallLimitMiddleware to api_names" in problem


def test_the_other_name_of_level_3_is_accepted(full_outline):
    slide = find_slide(full_outline, "level3_mechanism")
    slide["points"][3] = "InMemorySaver עם thread_id שומר את השיחה"
    slide["api_names"] = ["create_agent", "InMemorySaver"]
    assert problems_of(full_outline) == []
