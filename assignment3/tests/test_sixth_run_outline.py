"""The outline that a real run passed, although levels 2 to 4 did not show what they are known for."""

import shutil

from conftest import TEST_DATA

from deck_machine import settings
from deck_machine.powerpoint_builder import build_deck

# The start of each problem, in any order.
EXPECTED_PROBLEMS = (
    "Slide 15 ('l4_code_deep_agent'): the agent cannot know which labs exist",
    "Slide 15 ('l4_code_deep_agent'): expected_result must show every lab: add lab3, lab4",
    "Level 2 (תזמור) is missing a code slide that calls add_conditional_edges",
    "Level 2 (תזמור) does not explain add_edge",
    "Level 2 (תזמור) does not explain add_conditional_edges",
    "Level 3 (סוכן) does not explain ModelCallLimitMiddleware or InMemorySaver",
    "Level 4 (מסגרת עבודה לסוכן) does not explain task",
)


def test_the_first_build_reports_the_content_gaps_and_nothing_else(workspace):
    shutil.copy(settings.WORKSPACE_FOLDER / settings.BRIEF_FILE_NAME, workspace)
    shutil.copy(TEST_DATA / "sixth_run_round_1_outline.json", workspace / "outline.json")
    problems = build_deck("outline.json", "deck.pptx", workspace).problems
    assert len(problems) == len(EXPECTED_PROBLEMS), problems
    for expected in EXPECTED_PROBLEMS:
        assert any(problem.startswith(expected) for problem in problems), (expected, problems)
