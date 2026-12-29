from deck_machine import settings


def test_every_font_size_in_use_passes_the_minimum():
    assert min(settings.TITLE_SIZE, settings.TEXT_SIZE, settings.SMALL_TEXT_SIZE) >= settings.MINIMUM_TEXT_SIZE
    assert min(settings.CODE_SIZE, settings.SMALL_CODE_SIZE) >= settings.MINIMUM_CODE_SIZE


def test_every_level_has_a_name_and_a_color():
    assert set(settings.LEVEL_NAMES) == set(settings.LEVEL_COLORS) == {1, 2, 3, 4}
