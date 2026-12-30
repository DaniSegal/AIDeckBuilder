"""May this run be submitted? It must have passed, and be made from the files that are submitted."""

import json
from pathlib import Path

from deck_machine import settings
from deck_machine.file_hashes import has_recorded_hash


def find_accepted_round(run_folder: Path) -> Path:
    """The last round folder whose report says success."""
    report = _read_report(run_folder / settings.RUN_REPORT_FILE_NAME)
    if report.get("status") != "success":
        raise ValueError(f"{run_folder.name} did not succeed, so it cannot be submitted")
    rounds = sorted(run_folder.glob("round_*"), key=lambda folder: int(folder.name.split("_")[1]), reverse=True)
    for folder in rounds:
        report_file = folder / settings.ROUND_REPORT_FILE_NAME
        has_files = all(
            (folder / name).is_file()
            for name in (settings.DEFAULT_DECK_FILE_NAME, settings.OUTLINE_COPY_FILE_NAME)
        )
        if has_files and report_file.is_file() and _read_report(report_file).get("status") == "success":
            return folder
    raise ValueError(f"{run_folder.name} has no successful round with a deck and an outline")


def find_input_mismatches(run_folder: Path, workspace: Path) -> list[str]:
    """The Skill, the brief, the notes and the sources must be the ones the run read."""
    report = _read_report(run_folder / settings.RUN_REPORT_FILE_NAME)
    recorded = report.get("input_sha256")
    if not recorded:
        return [
            f"{run_folder.name} was made before the hashes of {', '.join(settings.RUN_INPUT_FILE_NAMES)} were "
            "recorded, so it cannot be checked: submit a newer run"
        ]
    skill_file = settings.SKILL_PATH.lstrip("/")
    wanted = {
        skill_file: report.get("skill_proof", {}).get("skill_sha256"),
        **{name: recorded.get(name) for name in settings.RUN_INPUT_FILE_NAMES},
    }
    return [
        f"{run_folder.name} was made with a different {Path(name).name} than the one in the workspace: "
        "submit a run of the current files, or restore that file"
        for name, file_hash in wanted.items()
        if not (workspace / name).is_file() or not has_recorded_hash(workspace / name, file_hash)
    ]


def _read_report(report_file: Path) -> dict:
    try:
        return json.loads(report_file.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise ValueError(f"{report_file.parent.name}/{report_file.name} cannot be read") from None
