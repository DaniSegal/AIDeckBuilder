"""Outline in, PowerPoint file out."""

from dataclasses import dataclass, field
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

from deck_machine import settings
from deck_machine.outline_checks import read_outline
from deck_machine.powerpoint_checks import check_deck_file
from deck_machine.safe_paths import check_output_name, resolve_inside_workspace
from deck_machine.slide_format import Outline, Source, read_sources, read_text_file
from deck_machine.slide_templates import add_slide
from deck_machine.text_fit import check_sources_fit


@dataclass
class BuildResult:
    status: str
    file_path: str | None = None
    slide_count: int = 0
    problems: list[str] = field(default_factory=list)


def build_deck(
    outline_path: str | Path, output_name: str, workspace: Path = settings.WORKSPACE_FOLDER
) -> BuildResult:
    """Success is reported only after the saved file was reopened and passed every check.

    The returned file path is relative to the workspace folder.
    """
    try:
        return _build(outline_path, output_name, workspace)
    except ValueError as error:
        return _fail(error.args or [str(error)])
    except OSError as error:
        # The error's own text holds the full path, which includes the user name.
        return _fail([f"A file or folder in the workspace could not be used: {error.strerror}"])


def _build(outline_path, output_name: str, workspace: Path) -> BuildResult:
    check_output_name(output_name)
    outline_file = resolve_inside_workspace(outline_path, workspace)
    outline_text = read_text_file(outline_file, f"Outline file '{outline_file.name[:60]}'")
    sources = read_sources(workspace / settings.SOURCES_FILE_NAME)
    outline, problems = read_outline(outline_text, set(sources))
    problems = [*check_sources_fit(sources), *problems]
    if problems:
        return _fail(problems)
    folder = _create_output_folder(workspace)
    (folder / settings.OUTLINE_COPY_FILE_NAME).write_text(outline_text, encoding="utf-8")
    file_path = folder / output_name
    save_deck(outline, sources, file_path)
    slide_count, problems = check_deck_file(file_path, outline, sources)
    status = "failed" if problems else "success"
    return BuildResult(status, file_path.relative_to(workspace.resolve()).as_posix(), slide_count, problems)


def _fail(problems) -> BuildResult:
    # A broken character in the input must not break printing or saving the report.
    readable = [str(p).encode("utf-8", "backslashreplace").decode("utf-8") for p in problems]
    return BuildResult("failed", problems=readable)


def save_deck(outline: Outline, sources: dict[str, Source], file_path: Path):
    """One presentation, all slides, saved once. Does not check the outline."""
    presentation = Presentation()
    presentation.slide_width = Inches(settings.SLIDE_WIDTH_INCHES)
    presentation.slide_height = Inches(settings.SLIDE_HEIGHT_INCHES)
    slide_numbers = {slide.id: number for number, slide in enumerate(outline.slides, start=1)}
    for slide in outline.slides:
        add_slide(presentation, slide, sources, slide_numbers)
    presentation.save(file_path)


def _create_output_folder(workspace: Path) -> Path:
    """A new folder for every build, so an earlier build is never overwritten."""
    output = resolve_inside_workspace(settings.OUTPUT_FOLDER_NAME, workspace)
    output.mkdir(parents=True, exist_ok=True)
    number = 1
    while True:
        folder = output / f"build_{number:03d}"
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            number += 1
