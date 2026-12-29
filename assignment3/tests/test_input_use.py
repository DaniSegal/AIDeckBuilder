import pytest

from deck_machine.input_use import find_ignored_inputs


@pytest.mark.parametrize("code", [
    "print(word)",
    "def show():\n    print(word)\nshow()",
    "word = word.upper()\nprint(word)",
    "word += '!'\nprint(word)",
    "for letter in word:\n    print(letter)",
    "class State:\n    word: str\nprint(State, word)",
    "def show(word):\n    return word\nprint(show(word))",
])
def test_an_input_that_the_code_reads_is_accepted(code):
    assert find_ignored_inputs('word = "lab"', code) == []


@pytest.mark.parametrize(("code", "expected"), [
    ('print("lab")', "never reads it"),
    ('def show(word):\n    return word\nprint(show("lab"))', "never reads it"),
    ('show = lambda word: word\nprint(show("lab"))', "never reads it"),
    ('word = {"content": "lab"}\nprint(word)', "sets word again"),
])
def test_an_input_that_the_code_ignores_is_reported(code, expected):
    [problem] = find_ignored_inputs('word = "lab"', code)
    assert expected in problem


def test_code_that_cannot_be_read_is_left_to_the_syntax_check():
    assert find_ignored_inputs("word =", "print(1)") == []
