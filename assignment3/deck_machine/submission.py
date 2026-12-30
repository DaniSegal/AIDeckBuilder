"""Packs one successful run for submission: the deck, the PDF, the outline and the evidence.

Everything is prepared and checked in a temporary folder first, so a refused run changes nothing.
"""

import filecmp
import json
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from deck_machine import settings
from deck_machine.pdf_export import PowerPointMissingError, export_pdf
from deck_machine.pdf_pages import check_page_count
from deck_machine.privacy_scan import find_private_content, list_published_files
from deck_machine.rebuild_check import check_outline_rebuilds_deck
from deck_machine.safe_paths import resolve_inside_workspace
from deck_machine.submission_files import list_evidence_files, place_files
from deck_machine.submitted_run import find_accepted_round, find_input_mismatches


@dataclass
class Submission:
    files: list[str]
    slide_count: int
    pdf_missing_reason: str | None = None


def prepare_submission(run_name: str, project: Path, export=export_pdf) -> Submission:
    """Raises ValueError, with every reason, when the run must not be submitted."""
    workspace = project / "workspace"
    run_folder = _find_run_folder(run_name, workspace)
    accepted_round = find_accepted_round(run_folder)
    if mismatches := find_input_mismatches(run_folder, workspace):
        raise ValueError("\n".join(mismatches))
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        _copy_deck_and_outline(accepted_round, stage)
        _copy_evidence(run_folder, stage)
        _keep_previous_final_run(run_name, project, stage)
        deck = stage / settings.FINAL_FOLDER_NAME / settings.DEFAULT_DECK_FILE_NAME
        outline = stage / "workspace" / settings.DEFAULT_OUTLINE_FILE_NAME
        slide_count, problems = check_outline_rebuilds_deck(outline, deck, workspace)
        pdf_missing_reason = _make_pdf(deck, project, export)
        pdf = deck.with_name(settings.FINAL_PDF_FILE_NAME)
        if pdf.is_file():
            problems += check_page_count(pdf, slide_count)
        staged = sorted(path for path in stage.rglob("*") if path.is_file())
        problems += find_private_content(staged, stage)
        problems += find_private_content(list_published_files(project), project)
        if problems:
            raise ValueError("\n".join(problems))
        files = [path.relative_to(stage).as_posix() for path in staged]
        place_files(stage, project, run_name)
    return Submission(files, slide_count, pdf_missing_reason)


def _find_run_folder(run_name: str, workspace: Path) -> Path:
    if not run_name.startswith("run_") or Path(run_name).name != run_name:
        raise ValueError("Give the name of a run folder only, such as run_20260101_120000")
    folder = resolve_inside_workspace(Path(settings.OUTPUT_FOLDER_NAME) / run_name, workspace)
    if not folder.is_dir():
        raise ValueError(f"There is no run {run_name} in workspace/{settings.OUTPUT_FOLDER_NAME}")
    return folder


def _copy_deck_and_outline(accepted_round: Path, stage: Path):
    _copy(accepted_round / settings.DEFAULT_DECK_FILE_NAME,
          stage / settings.FINAL_FOLDER_NAME / settings.DEFAULT_DECK_FILE_NAME)
    _copy(accepted_round / settings.OUTLINE_COPY_FILE_NAME,
          stage / "workspace" / settings.DEFAULT_OUTLINE_FILE_NAME)


def _copy_evidence(run_folder: Path, stage: Path):
    """The submitted run, and every other run beside it, failed ones too."""
    for other in sorted(run_folder.parent.glob("run_*")):
        place = settings.FINAL_RUN_FOLDER if other == run_folder else f"{settings.EARLIER_RUNS_FOLDER}/{other.name}"
        _copy_run_evidence(other, stage / place)


def _keep_previous_final_run(run_name: str, project: Path, stage: Path):
    """The run that was submitted before may not be on this computer: its evidence moves to the earlier runs."""
    previous = project / settings.FINAL_RUN_FOLDER
    previous_name = _read_run_name(previous)
    kept = f"{settings.EARLIER_RUNS_FOLDER}/{previous_name}"
    if previous_name in (None, run_name) or (project / kept).exists() or (stage / kept).exists():
        return
    _copy_run_evidence(previous, stage / kept)


def _read_run_name(run_evidence: Path) -> str | None:
    """A round report names its deck, such as output/run_1/round_1/deck.pptx."""
    for report_file in sorted(run_evidence.glob(f"round_*/{settings.ROUND_REPORT_FILE_NAME}")):
        try:
            deck = json.loads(report_file.read_text(encoding="utf-8-sig"))["deck"]
            return next(part for part in Path(deck).parts if part.startswith("run_"))
        except (OSError, ValueError, KeyError, TypeError, StopIteration):
            continue
    return "run_submitted_before" if list_evidence_files(run_evidence) else None


def _copy_run_evidence(run_folder: Path, target: Path):
    for relative in list_evidence_files(run_folder):
        _copy(run_folder / relative, target / relative)


def _copy(source: Path, target: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def _make_pdf(deck: Path, project: Path, export) -> str | None:
    """Without PowerPoint, a PDF that was exported by hand from the very same deck is kept."""
    pdf = deck.with_name(settings.FINAL_PDF_FILE_NAME)
    try:
        export(deck, pdf)
        return None
    except PowerPointMissingError as error:
        old_deck = project / settings.FINAL_FOLDER_NAME / deck.name
        old_pdf = old_deck.with_name(pdf.name)
        if old_pdf.is_file() and old_deck.is_file() and filecmp.cmp(old_deck, deck, shallow=False):
            _copy(old_pdf, pdf)
            return None
        return str(error)
