"""The outline that a real run passed, although it faked a result and skipped a building block."""

import shutil

from conftest import TEST_DATA

from deck_machine import settings
from deck_machine.powerpoint_builder import build_deck

FAKED_LINES = ('print("study_guide.md")', 'print("# Labs")', 'print("- lab2: LangGraph")')


def test_the_first_build_reports_the_faked_prints_and_the_missing_model_slide(workspace):
    shutil.copy(settings.WORKSPACE_FOLDER / settings.BRIEF_FILE_NAME, workspace)
    shutil.copy(TEST_DATA / "fifth_run_round_1_outline.json", workspace / "outline.json")
    problems = build_deck("outline.json", "deck.pptx", workspace).problems
    assert len(problems) == len(FAKED_LINES) + 1, problems
    for line, problem in zip(FAKED_LINES, problems):
        assert problem.startswith(f"Slide 14 ('l4_code'): delete this line from code: {line} "), problem
    assert problems[-1].startswith(
        "Level 1 (אבני בניין) is missing a code slide that calls ChatOpenAI and bind_tools"
    )
