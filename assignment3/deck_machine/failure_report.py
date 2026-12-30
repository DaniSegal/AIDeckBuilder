"""Writes the failure demos as a page to read and as data."""

import json
from dataclasses import asdict
from pathlib import Path

from deck_machine import settings
from deck_machine.failure_demos import Demo

# In the submitted run the agent repaired what the checks reported.
REPAIRED_ROUND = 2


def write_failure_report(folder: Path, demos: list[Demo], project: Path):
    folder.mkdir(parents=True, exist_ok=True)
    repair = read_real_repair(project)
    (folder / "report.md").write_text(format_failure_report(demos, repair), encoding="utf-8", newline="\n")
    content = {
        "demos": [asdict(demo) | {"caught": demo.is_caught, "passed": demo.passed} for demo in demos],
        "real_repair": repair,
    }
    text = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
    (folder / "report.json").write_text(text, encoding="utf-8", newline="\n")


def format_failure_report(demos: list[Demo], repair: dict | None) -> str:
    lines = [
        "# Failures on purpose",
        "",
        "Made by `python show_failures.py` from `workspace/outline.json`, with the real checks. No AI.",
    ]
    for number, demo in enumerate(demos, start=1):
        lines += [
            "",
            f"## {number}. {demo.name.capitalize()}: {'caught' if demo.is_caught else 'NOT CAUGHT'}",
            "",
            f"**Broken:** {demo.broken}.",
            "",
            "**Reported:**",
            *(f"- {problem}" for problem in demo.reported or ["nothing"]),
            "",
            f"**Handled:** {demo.handled}",
            "",
            f"**After repair:** {'passes, no problems' if not demo.problems_after_repair else 'STILL FAILS'}",
            *(f"- {problem}" for problem in demo.problems_after_repair),
        ]
        if demo.stray_files:
            lines += ["", f"**Files that should not exist:** {', '.join(demo.stray_files)}"]
    return "\n".join([*lines, "", "## A real repair by the agent", "", _describe_repair(repair), ""])


def read_real_repair(project: Path) -> dict | None:
    """What the second round of a real run fixed. None when the evidence is not there."""
    relative = Path(
        settings.FINAL_RUN_FOLDER, f"round_{REPAIRED_ROUND}", settings.ROUND_REPORT_FILE_NAME
    )
    try:
        report = json.loads((project / relative).read_text(encoding="utf-8-sig"))
        return {
            "report": relative.as_posix(),
            "status": report["status"],
            "fixed": report["recheck"]["fixed"],
            "still_failing": report["recheck"]["still_failing"],
            "new": report["recheck"]["new"],
        }
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _describe_repair(repair: dict | None) -> str:
    if repair is None:
        return f"The report of round {REPAIRED_ROUND} of the submitted run is not here."
    return "\n".join([
        f"The demos above use no model. The whole loop, with the agent, is in `{repair['report']}`: "
        f"round {REPAIRED_ROUND} ended with status {repair['status']}, with "
        f"{len(repair['still_failing'])} problems still failing and {len(repair['new'])} new ones. "
        "It fixed what round 1 reported:",
        "",
        *(f"- {problem}" for problem in repair["fixed"]),
    ])
