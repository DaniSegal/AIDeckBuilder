from deck_machine import settings
from deck_machine.outline_checks import check_slides
from deck_machine.slide_format import Outline, Slide, Source
from deck_machine.text_fit import (
    check_sources_fit,
    check_text_fits,
    choose_points_style,
    find_code_box_height,
    find_points_box,
)


def explanation(**fields) -> Slide:
    base = dict(id="a", type="explanation", title="כותרת", level=1, speaker_notes="הערה", source_ids=["lab1"])
    return Slide.model_validate({**base, "points": ["נקודה קצרה"], **fields})


def test_ordinary_text_fits():
    assert check_text_fits(explanation()) == []


def test_text_that_wraps_too_much_says_how_much_to_shorten():
    [problem] = check_text_fits(explanation(points=["מילים ארוכות " * 40] * 3))
    assert "points does not fit its box" in problem and "Shorten it by about" in problem


def test_few_short_points_get_large_text():
    box = find_points_box(0)
    assert choose_points_style(["נקודה קצרה"] * 4, box)[0] == settings.LARGE_TEXT_SIZE


def test_many_or_long_points_keep_the_usual_size():
    assert choose_points_style(["נקודה קצרה"] * 5, find_points_box(0))[0] == settings.TEXT_SIZE
    long_points = ["מילים ארוכות " * 12] * 4
    assert choose_points_style(long_points, find_points_box(3))[0] == settings.TEXT_SIZE


def test_ordinary_hebrew_at_the_character_limits_fits():
    sentence = "הפונקציה מקבלת את ההודעות ומחזירה תשובה מלאה למשתמש, עם כלי, מצב וזיכרון לפי הצורך " * 2
    point, callout = sentence[: settings.MAXIMUM_POINT_CHARACTERS], sentence[: settings.MAXIMUM_CALLOUT_CHARACTERS]
    api_names = ["create_deep_agent"]
    assert check_text_fits(explanation(points=[point] * 4, api_names=api_names, limitation=callout,
                                       use_case=callout)) == []
    assert check_text_fits(explanation(points=[point] * 5)) == []


def test_a_title_must_stay_on_one_line():
    [problem] = check_text_fits(explanation(title="W" * 40))
    assert problem.startswith("title is wider than its box")


def test_the_code_box_grows_with_the_code_within_its_limits():
    assert find_code_box_height(1) == settings.SHORTEST_CODE_BOX
    assert settings.SHORTEST_CODE_BOX < find_code_box_height(13) <= settings.CODE_BOX[3]
    assert find_code_box_height(100) == settings.CODE_BOX[3]


def test_the_code_limits_fit_their_boxes(design_sample, sources):
    """Text exactly at a limit of characters must pass the limit and the width estimate."""
    slide = next(slide for slide in design_sample.slides if slide.type == "code")
    longest_panel = 'question = "' + "a" * (settings.MAXIMUM_SIDE_PANEL_LINE_CHARACTERS - 13) + '"'
    longest_line = "print(question)  # ".ljust(settings.MAXIMUM_CODE_LINE_CHARACTERS, "x")
    at_the_limit = slide.model_copy(update={
        "code": longest_line,
        "code_input": longest_panel,
        "expected_result": longest_panel,
    })
    assert len(longest_panel) == settings.MAXIMUM_SIDE_PANEL_LINE_CHARACTERS
    assert check_slides(Outline(slides=[at_the_limit]), set(sources)) == []
    over = slide.model_copy(update={"code": longest_line + "x"})
    assert any("too long" in p for p in check_slides(Outline(slides=[over]), set(sources)))


def test_every_approved_source_fits_the_sources_slide(sources):
    assert check_sources_fit(sources) == []


def test_a_source_title_that_would_wrap_is_reported():
    source = Source(id="long", title="כותרת " * 30, url="https://example.com", type="official_docs", checked_date="2026-12-25")
    [problem] = check_sources_fit({"long": source})
    assert "Source 'long' in sources.json: title is wider" in problem
