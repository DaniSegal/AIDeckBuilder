"""Outline in, PowerPoint file out."""

from dataclasses import dataclass, field
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

from deck_machine import settings
from deck_machine.example_runner import check_examples
from deck_machine.outline_checks import read_outline
from deck_machine.powerpoint_checks import check_deck_file
from deck_machine.safe_paths import check_output_name, resolve_inside_workspace
from deck_machine.scenario_checks import check_scenario, read_scenario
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
    outline_path: str | Path,
    output_name: str,
    workspace: Path = settings.WORKSPACE_FOLDER,
    folder: Path | None = None,
) -> BuildResult:
    """Success is reported only after the saved file was reopened and passed every check.

    The returned file path is relative to the workspace folder. A given folder, inside the
    workspace, receives the outline even when it is rejected. Without one, a new folder is
    created for an accepted outline only.
    """
    try:
        return _build(outline_path, output_name, workspace, folder)
    except ValueError as error:
        return _fail(error.args or [str(error)])
    except OSError as error:
        # The error's own text holds the full path, which includes the user name.
        return _fail([f"A file or folder in the workspace could not be used: {error.strerror}"])


def _build(outline_path, output_name: str, workspace: Path, folder: Path | None) -> BuildResult:
    check_output_name(output_name)
    outline_file = resolve_inside_workspace(outline_path, workspace)
    outline_text = read_text_file(outline_file, f"Outline file '{outline_file.name[:60]}'")
    if folder is not None:
        folder = resolve_inside_workspace(folder, workspace)
        _save_outline_copy(folder, outline_text)
    sources = read_sources(workspace / settings.SOURCES_FILE_NAME)
    outline, numbers, problems = read_outline(outline_text, set(sources))
    problems = [*check_sources_fit(sources), *problems]
    if outline is not None:
        scenario = read_scenario(workspace / settings.BRIEF_FILE_NAME)
        problems += check_scenario(outline, numbers, scenario)
        problems += check_examples(outline, numbers)
    if problems:
        return _fail(problems)
    if folder is None:
        folder = _create_output_folder(workspace)
        _save_outline_copy(folder, outline_text)
    file_path = folder / output_name
    save_deck(outline, sources, file_path)
    slide_count, problems = check_deck_file(file_path, outline, sources)
    status = "failed" if problems else "success"
    return BuildResult(status, file_path.relative_to(workspace.resolve()).as_posix(), slide_count, problems)


def _save_outline_copy(folder: Path, outline_text: str):
    (folder / settings.OUTLINE_COPY_FILE_NAME).write_text(outline_text, encoding="utf-8")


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
    _describe_file(presentation, outline)
    presentation.save(file_path)


def _describe_file(presentation, outline: Outline):
    """Replaces the library's own default author data, which names a person."""
    opening = next((slide for slide in outline.slides if slide.topic == "opening"), None)
    properties = presentation.core_properties
    properties.author = properties.last_modified_by = settings.DECK_AUTHOR
    properties.title = opening.title[:255] if opening else ""
    properties.comments = ""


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
