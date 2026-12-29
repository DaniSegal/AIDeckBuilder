"""START: brief -> agent -> deck. This calls a paid model."""

import os
import sys
from pathlib import Path

import dotenv

from deck_machine import settings
from deck_machine.deck_agent import create_model
from deck_machine.fix_loop import RunOutcome, create_deck

ENVIRONMENT_FILE = Path(__file__).resolve().parent / ".env"


def main(environment_file: Path = ENVIRONMENT_FILE) -> int:
    # Windows consoles often cannot print Hebrew with their default encoding.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    dotenv.load_dotenv(environment_file)
    if not os.environ.get("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is missing. Put it in the .env file of this folder, as in .env.example.")
        return 1
    outcome = create_deck(create_model())
    print_outcome(outcome)
    return 0 if outcome.status == "success" else 1


def print_outcome(outcome: RunOutcome):
    print(f"Status:  {outcome.status}")
    if outcome.stop_reason:
        print(f"Stopped: {outcome.stop_reason}")
    if outcome.deck_path:
        print(f"Deck:    {outcome.deck_path} (inside the workspace folder)")
    folder = outcome.folder.relative_to(settings.WORKSPACE_FOLDER.resolve()).as_posix()
    print(f"Reports: {folder} (inside the workspace folder)")
    for warning in outcome.warnings:
        print(f"Warning: {warning}")
    for problem in outcome.problems:
        print(f"- {problem}")


if __name__ == "__main__":
    sys.exit(main())
