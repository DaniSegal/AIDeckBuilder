"""START: pack one successful run for submission. No AI, no API key, no cost.

    python prepare_submission.py run_20260101_120000
"""

import argparse
import sys

from deck_machine import settings
from deck_machine.pdf_export import MANUAL_WAY
from deck_machine.submission import Submission, prepare_submission

PACKED, REFUSED, PACKED_WITHOUT_PDF = 0, 1, 2


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    run_name = read_run_name()
    try:
        submission = prepare_submission(run_name, settings.WORKSPACE_FOLDER.parent)
    except ValueError as error:
        print(f"Refused, nothing was changed:\n{error}")
        return REFUSED
    except OSError as error:
        # The error's own text holds the full path, which includes the user name.
        print(f"A file could not be used: {error.strerror}. Close the deck or PDF if it is open, and run again")
        return REFUSED
    print_submission(run_name, submission)
    return PACKED_WITHOUT_PDF if submission.pdf_missing_reason else PACKED


def read_run_name() -> str:
    parser = argparse.ArgumentParser(description="Pack one successful run for submission.")
    parser.add_argument("run", help="name of a folder inside workspace/output")
    return parser.parse_args().run


def print_submission(run_name: str, submission: Submission):
    print(f"Packed {run_name}: {submission.slide_count} slides")
    for file_name in submission.files:
        print(f"  {file_name}")
    print("Checked: the outline rebuilds to the same slide texts and notes; no secrets or personal paths")
    if submission.pdf_missing_reason:
        print(f"NO PDF: {submission.pdf_missing_reason}. By hand: {MANUAL_WAY} in the final folder, then run again")
    else:
        print("Checked: the PDF has one page per slide")


if __name__ == "__main__":
    sys.exit(main())
