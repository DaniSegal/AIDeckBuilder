"""The model copies the patterns of the notes, so they must pass the rules of a code slide."""

import ast
import re

import pytest

from deck_machine import settings
from deck_machine.example_safety import find_missing_imports

NOTES = (settings.WORKSPACE_FOLDER / settings.SOURCE_NOTES_FILE_NAME).read_text(encoding="utf-8")
PATTERNS = re.findall(r"^```python\n(.*?)^```$", NOTES, re.DOTALL | re.MULTILINE)


def test_every_pattern_is_found():
    assert len(PATTERNS) == NOTES.count("```python") >= 6


@pytest.mark.parametrize("code", PATTERNS)
def test_a_pattern_fits_a_code_slide(code):
    lines = code.rstrip("\n").split("\n")
    assert len(lines) <= settings.MAXIMUM_CODE_LINES
    assert max(map(len, lines)) <= settings.MAXIMUM_CODE_LINE_CHARACTERS
    assert "\t" not in code
    ast.parse(code)
    assert find_missing_imports(code) == []
