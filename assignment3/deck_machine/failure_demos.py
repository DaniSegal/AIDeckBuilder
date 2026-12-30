"""Breaks a good deck on purpose and records what the real checks say. No AI, no cost.

Every demo works in its own temporary workspace, so the real one is never touched.
"""

import json
import shutil
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from unittest import mock

from deck_machine import settings
from deck_machine.powerpoint_builder import BuildResult, build_deck

REMOVED_LEVEL = 3
FIX_ROUNDS = (
    f"In a run these messages go back to the agent, at most {settings.MAXIMUM_FIX_ROUNDS} fix rounds; "
    "a problem that stays ends the run with status failed."
)
REFUSED_NAME = (
    "Refused before anything is read or written. In a run build_deck answers 'refused' to the agent, "
    "which does not use up the round's build."
)


@dataclass
class Demo:
    name: str
    broken: str
    expected: str
    reported: list[str]
    handled: str
    problems_after_repair: list[str]
    stray_files: list[str]

    @property
    def is_caught(self) -> bool:
        return any(self.expected in problem for problem in self.reported) and not self.stray_files

    @property
    def passed(self) -> bool:
        return self.is_caught and not self.problems_after_repair


def run_failure_demos(outline_file: Path, workspace: Path = settings.WORKSPACE_FOLDER) -> list[Demo]:
    outline_text = outline_file.read_text(encoding="utf-8-sig")
    return [
        show_missing_level(outline_text, workspace),
        show_name_outside_folder(outline_text, workspace),
        show_absolute_path(outline_text, workspace),
        show_text_too_long(outline_text, workspace),
        show_shape_outside_slide(outline_text, workspace),
    ]


def show_missing_level(outline_text: str, workspace: Path) -> Demo:
    outline = json.loads(outline_text)
    outline["slides"] = [slide for slide in outline["slides"] if slide.get("level") != REMOVED_LEVEL]
    level = f"Level {REMOVED_LEVEL} ({settings.LEVEL_NAMES[REMOVED_LEVEL]})"
    return _show_broken_outline(
        "missing level", f"All slides of level {REMOVED_LEVEL} were removed from the outline",
        f"{level} has 0 content slides", json.dumps(outline, ensure_ascii=False), outline_text, workspace,
    )


def show_text_too_long(outline_text: str, workspace: Path) -> Demo:
    outline = json.loads(outline_text)
    slide = outline["slides"][1]
    slide["title"] = "א" * (settings.MAXIMUM_TITLE_CHARACTERS + 1)
    return _show_broken_outline(
        "text too long", f"The title of slide 2 was made longer than {settings.MAXIMUM_TITLE_CHARACTERS} characters",
        "title is too long", json.dumps(outline, ensure_ascii=False), outline_text, workspace,
    )


def show_name_outside_folder(outline_text: str, workspace: Path) -> Demo:
    with _open_copy(outline_text, workspace) as copy:
        result = _build(copy, "../deck.pptx")
        return Demo(
            "output name outside the folder", "The deck was asked to be saved as ../deck.pptx",
            "is not allowed", result.problems, REFUSED_NAME,
            _build(copy).problems, _list_decks(copy.parent, allowed=copy / settings.OUTPUT_FOLDER_NAME),
        )


def show_absolute_path(outline_text: str, workspace: Path) -> Demo:
    with _open_copy(outline_text, workspace) as copy:
        outside = copy.parent / "outside"
        outside.mkdir()
        target = str(outside / settings.DEFAULT_DECK_FILE_NAME)
        result = _build(copy, target)
        # The message quotes the path, which holds this computer's folders.
        shown = [p.replace(repr(target[:60]), "'<an absolute path>'") for p in result.problems]
        return Demo(
            "absolute output path", "The deck was asked to be saved to a full path in another folder",
            "is not allowed", shown, REFUSED_NAME,
            _build(copy).problems, _list_decks(copy.parent, allowed=copy / settings.OUTPUT_FOLDER_NAME),
        )


def show_shape_outside_slide(outline_text: str, workspace: Path) -> Demo:
    """The outline is fine here, so only build_deck's check of the finished file can notice."""
    left, _top, width, height = settings.CODE_NOTE_BOX
    below_the_slide = (left, settings.SLIDE_HEIGHT_INCHES, width, height)
    with _open_copy(outline_text, workspace) as copy:
        with mock.patch.object(settings, "CODE_NOTE_BOX", below_the_slide):
            result = _build(copy)
        return Demo(
            "shape outside the slide",
            "The layout was broken on purpose: the note of every code slide was placed below the slide",
            "reaches outside the slide", result.problems,
            "The status is failed although a file was written, so it is never reported as done. " + FIX_ROUNDS,
            _build(copy).problems, [],
        )


def _show_broken_outline(
    name: str, broken: str, expected: str, broken_text: str, good_text: str, workspace: Path
) -> Demo:
    with _open_copy(broken_text, workspace) as copy:
        result = _build(copy)
        stray_files = _list_decks(copy.parent)
        (copy / settings.DEFAULT_OUTLINE_FILE_NAME).write_text(good_text, encoding="utf-8")
        handled = "build_deck answers failed and saves no deck. " + FIX_ROUNDS
        return Demo(name, broken, expected, result.problems, handled, _build(copy).problems, stray_files)


@contextmanager
def _open_copy(outline_text: str, workspace: Path):
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary).resolve() / "workspace"
        copy.mkdir()
        for name in (settings.SOURCES_FILE_NAME, settings.BRIEF_FILE_NAME):
            shutil.copy(workspace / name, copy)
        (copy / settings.DEFAULT_OUTLINE_FILE_NAME).write_text(outline_text, encoding="utf-8")
        yield copy


def _build(workspace: Path, output_name: str = settings.DEFAULT_DECK_FILE_NAME) -> BuildResult:
    return build_deck(settings.DEFAULT_OUTLINE_FILE_NAME, output_name, workspace)


def _list_decks(folder: Path, allowed: Path | None = None) -> list[str]:
    """Decks that should not exist. Those in the allowed folder are the repaired builds."""
    return [
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*.pptx")
        if allowed is None or not path.is_relative_to(allowed)
    ]
