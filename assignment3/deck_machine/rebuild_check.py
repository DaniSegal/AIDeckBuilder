"""Is the deck exactly what its outline builds, and does it pass the checks of a saved file?

Every part of the two files is compared, so a change made by hand in PowerPoint is noticed.
"""

import shutil
import tempfile
import zipfile
from pathlib import Path

from pptx import Presentation

from deck_machine import settings
from deck_machine.outline_checks import read_outline
from deck_machine.powerpoint_builder import build_deck
from deck_machine.powerpoint_checks import check_deck_file
from deck_machine.slide_format import read_sources

# Dates and names, not the look of the deck.
UNCOMPARED_FOLDER = "docProps/"


def check_outline_rebuilds_deck(outline: Path, deck: Path, workspace: Path) -> tuple[int, list[str]]:
    """Returns the number of slides of the deck and every problem."""
    slide_count = len(Presentation(deck).slides)
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary)
        for name in (settings.SOURCES_FILE_NAME, settings.BRIEF_FILE_NAME):
            shutil.copy(workspace / name, copy)
        shutil.copy(outline, copy / settings.DEFAULT_OUTLINE_FILE_NAME)
        result = build_deck(settings.DEFAULT_OUTLINE_FILE_NAME, settings.DEFAULT_DECK_FILE_NAME, copy)
        if result.status != "success":
            return slide_count, [f"The outline does not rebuild: {problem}" for problem in result.problems]
        sources = read_sources(copy / settings.SOURCES_FILE_NAME)
        content, _numbers, _problems = read_outline(outline.read_text(encoding="utf-8-sig"), set(sources))
        problems = check_deck_file(deck, content, sources)[1]
        problems += [
            f"{name} of the deck differs from a fresh build of its outline: the deck was changed by hand, "
            "or was built by other code"
            for name in _list_different_parts(deck, copy / result.file_path)
        ]
    return slide_count, problems


def _list_different_parts(deck: Path, rebuilt: Path) -> list[str]:
    before, after = _read_parts(deck), _read_parts(rebuilt)
    return sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))


def _read_parts(file_path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(file_path) as package:
        return {
            name: package.read(name) for name in package.namelist() if not name.startswith(UNCOMPARED_FOLDER)
        }
