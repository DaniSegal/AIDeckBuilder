from deck_machine import settings
from deck_machine.slide_format import Slide, Source
from deck_machine.text_fit import check_sources_fit, check_text_fits, find_code_box_height


def explanation(**fields) -> Slide:
    base = dict(id="a", type="explanation", title="כותרת", level=1, speaker_notes="הערה", source_ids=["lab1"])
    return Slide.model_validate({**base, "points": ["נקודה קצרה"], **fields})


def test_ordinary_text_fits():
    assert check_text_fits(explanation()) == []


def test_text_that_wraps_too_much_says_how_much_to_shorten():
    [problem] = check_text_fits(explanation(points=["מילים ארוכות " * 40] * 3))
    assert "points does not fit its box" in problem and "Shorten it by about" in problem


def test_a_title_must_stay_on_one_line():
    [problem] = check_text_fits(explanation(title="W" * 40))
    assert problem.startswith("title is wider than its box")


def test_the_code_box_grows_with_the_code_within_its_limits():
    assert find_code_box_height(1) == settings.SHORTEST_CODE_BOX
    assert settings.SHORTEST_CODE_BOX < find_code_box_height(13) <= settings.CODE_BOX[3]
    assert find_code_box_height(100) == settings.CODE_BOX[3]


def test_every_approved_source_fits_the_sources_slide(sources):
    assert check_sources_fit(sources) == []


def test_a_source_title_that_would_wrap_is_reported():
    source = Source(id="long", title="כותרת " * 30, url="https://example.com", type="official_docs", checked_date="2026-12-25")
    [problem] = check_sources_fit({"long": source})
    assert "Source 'long' in sources.json: title is wider" in problem
