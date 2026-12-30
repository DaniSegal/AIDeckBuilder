"""START: break the deck on purpose and show that every failure is caught. No AI, no cost."""

import sys

from deck_machine import settings
from deck_machine.failure_demos import Demo, run_failure_demos
from deck_machine.failure_report import write_failure_report


def main() -> int:
    # Windows consoles often cannot print Hebrew with their default encoding.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    project = settings.WORKSPACE_FOLDER.parent
    outline_file = settings.WORKSPACE_FOLDER / settings.DEFAULT_OUTLINE_FILE_NAME
    if not outline_file.is_file():
        print(f"There is no workspace/{outline_file.name}: pack a run with prepare_submission.py first")
        return 1
    demos = run_failure_demos(outline_file)
    write_failure_report(project / settings.FAILURE_DEMOS_FOLDER, demos, project)
    print_demos(demos)
    return 0 if all(demo.passed for demo in demos) else 1


def print_demos(demos: list[Demo]):
    for demo in demos:
        outcome = "caught, and passes after repair" if demo.passed else "FAILED"
        print(f"{demo.name}: {outcome}")
        for problem in demo.reported:
            print(f"  - {problem}")
    print(f"Report: {settings.FAILURE_DEMOS_FOLDER}/report.md and report.json")


if __name__ == "__main__":
    sys.exit(main())
