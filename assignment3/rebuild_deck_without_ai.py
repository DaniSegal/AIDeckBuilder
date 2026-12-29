"""START: rebuild a deck from an existing outline. No AI, no API key, no cost."""

import argparse
import sys
from pathlib import Path

from deck_machine import settings
from deck_machine.powerpoint_builder import BuildResult, build_deck


def main() -> int:
    # Windows consoles often cannot print Hebrew with their default encoding.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    arguments = read_arguments()
    result = build_deck(Path(arguments.outline).absolute(), arguments.name)
    print_result(result)
    return 0 if result.status == "success" else 1


def read_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rebuild a PowerPoint deck from an outline, without AI.")
    parser.add_argument(
        "outline",
        nargs="?",
        default=settings.WORKSPACE_FOLDER / settings.DEFAULT_OUTLINE_FILE_NAME,
        help="outline file inside the workspace folder (default: workspace/outline.json)",
    )
    parser.add_argument("--name", default=settings.DEFAULT_DECK_FILE_NAME, help="deck file name, ending in .pptx")
    return parser.parse_args()


def print_result(result: BuildResult):
    print(f"Status: {result.status}")
    if result.file_path:
        print(f"File:   {result.file_path} (inside the workspace folder)")
        print(f"Slides: {result.slide_count}")
    for problem in result.problems:
        print(f"- {problem}")


if __name__ == "__main__":
    sys.exit(main())
