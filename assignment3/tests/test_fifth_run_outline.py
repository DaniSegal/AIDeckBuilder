"""The outline that a real run passed, although it faked a result and skipped a building block."""

import shutil

from conftest import TEST_DATA

from deck_machine import settings
from deck_machine.powerpoint_builder import build_deck

FAKED_LINES = ('print("study_guide.md")', 'print("# Labs")', 'print("- lab2: LangGraph")')


# Content that the deck also lacked.
CONTENT_GAPS = (
    "Level 1 (אבני בניין) is missing a code slide that calls ChatOpenAI and bind_tools",
    "Level 2 (תזמור) is missing a code slide that calls add_conditional_edges",
    "Level 2 (תזמור) does not explain add_edge",
    "Level 2 (תזמור) does not explain add_conditional_edges",
    "Level 3 (סוכן) does not explain ModelCallLimitMiddleware or InMemorySaver",
    "Slide 14 ('l4_code'): the agent cannot know which labs exist",
    "Slide 14 ('l4_code'): expected_result must show every lab: add lab1, lab3, lab4",
)


def test_the_first_build_reports_the_faked_prints_and_the_missing_model_slide(workspace):
    shutil.copy(settings.WORKSPACE_FOLDER / settings.BRIEF_FILE_NAME, workspace)
    shutil.copy(TEST_DATA / "fifth_run_round_1_outline.json", workspace / "outline.json")
    problems = build_deck("outline.json", "deck.pptx", workspace).problems
    expected = [f"Slide 14 ('l4_code'): delete this line from code: {line} " for line in FAKED_LINES]
    expected += CONTENT_GAPS
    assert len(problems) == len(expected), problems
    for start in expected:
        assert any(problem.startswith(start) for problem in problems), (start, problems)
