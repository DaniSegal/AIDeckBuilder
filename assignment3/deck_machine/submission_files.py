"""Which files the packing command makes, and how a new result replaces the old one."""

import os
import shutil
import tempfile
from pathlib import Path

from deck_machine import settings


def list_evidence_files(run_folder: Path) -> list[Path]:
    """The log, the reports and the outlines of one run, relative to its folder. No decks."""
    patterns = (
        settings.LOG_FILE_NAME,
        settings.RUN_REPORT_FILE_NAME,
        f"round_*/{settings.ROUND_REPORT_FILE_NAME}",
        f"round_*/{settings.OUTLINE_COPY_FILE_NAME}",
    )
    return sorted(path.relative_to(run_folder) for pattern in patterns for path in run_folder.glob(pattern))


def place_files(stage: Path, project: Path, run_name: str):
    """All or nothing: the old result is set aside first, and put back when anything fails.

    A file that is open in another program cannot be moved, so it stops the command before any change.
    """
    old = [path for path in _list_old_result(stage, project, run_name) if path.is_file()]
    with tempfile.TemporaryDirectory(dir=project, prefix=".packing_") as temporary:
        aside = Path(temporary)
        moved = []
        try:
            for file_path in old:
                _move(file_path, aside / file_path.relative_to(project))
                moved.append(file_path)
            shutil.copytree(stage, project, dirs_exist_ok=True)
        except OSError:
            _put_back(stage, project, aside, old, moved)
            raise
    for folder in _list_run_folders(stage, project, run_name):
        _remove_empty_folders(folder)


def _list_old_result(stage: Path, project: Path, run_name: str) -> list[Path]:
    """Only files of the kind this command makes. Other files stay.

    The evidence of an earlier run that is not on this computer, as in a fresh clone, stays too.
    """
    final = project / settings.FINAL_FOLDER_NAME
    old = [
        final / settings.DEFAULT_DECK_FILE_NAME,
        final / settings.FINAL_PDF_FILE_NAME,
        project / "workspace" / settings.DEFAULT_OUTLINE_FILE_NAME,
    ]
    for folder in _list_run_folders(stage, project, run_name):
        old += [folder / relative for relative in list_evidence_files(folder)]
    return old


def _list_run_folders(stage: Path, project: Path, run_name: str) -> list[Path]:
    """The evidence folders of the project that the new result replaces."""
    staged_runs = stage / settings.EARLIER_RUNS_FOLDER
    replaced = {run_name, *(folder.name for folder in staged_runs.glob("*"))}
    return [
        project / settings.FINAL_RUN_FOLDER,
        *(project / settings.EARLIER_RUNS_FOLDER / name for name in sorted(replaced)),
    ]


def _move(source: Path, target: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(source, target)


def _put_back(stage: Path, project: Path, aside: Path, old: list[Path], moved: list[Path]):
    """Removes the files that are new, then returns every file that was set aside."""
    for staged in stage.rglob("*"):
        target = project / staged.relative_to(stage)
        if staged.is_file() and target not in old:
            target.unlink(missing_ok=True)
    # Moving back overwrites a new copy that took the place of an old file.
    for file_path in moved:
        _move(aside / file_path.relative_to(project), file_path)


def _remove_empty_folders(folder: Path):
    for inner in [*sorted(folder.glob("round_*")), folder]:
        if inner.is_dir() and not any(inner.iterdir()):
            inner.rmdir()
