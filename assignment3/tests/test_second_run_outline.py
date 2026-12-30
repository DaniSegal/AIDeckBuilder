"""The outline that a real run accepted, although its content had mistakes. Built with the real brief."""

import shutil

from conftest import TEST_DATA

from deck_machine import settings
from deck_machine.powerpoint_builder import build_deck

# The start of each problem, in any order.
EXPECTED_PROBLEMS = (
    "Slide 2 ('goals'): too few points (3, at least 4)",
    "Slide 3 ('architecture'): too few points (0, at least 2)",
    "Slide 5 ('l1_code'): code_input sets lab_id, but the code never reads it",
    "Slide 11 ('l3_code'): code_input sets question, but the code sets question again",
    "Slide 14 ('l4_code'): code_input sets task, but the code sets task again",
    "Slide 14 ('l4_code'): the code does not use find_lab",
    "Slide 14 ('l4_code'): the level 4 task must write study_guide.md",
    "Slide 14 ('l4_code'): expected_result must show the file name study_guide.md",
    "Level 1 (אבני בניין) is missing a code slide that calls ChatOpenAI and bind_tools",
    "Level 2 (תזמור) is missing a code slide that calls add_conditional_edges",
    "Level 2 (תזמור) does not explain add_conditional_edges",
    "Level 3 (סוכן) does not explain ModelCallLimitMiddleware or InMemorySaver",
    "Slide 14 ('l4_code'): the agent cannot know which labs exist",
    "Slide 14 ('l4_code'): expected_result must show every lab: add lab1, lab2, lab3, lab4",
)


def test_the_first_build_reports_the_content_mistakes_and_nothing_else(workspace):
    shutil.copy(settings.WORKSPACE_FOLDER / settings.BRIEF_FILE_NAME, workspace)
    shutil.copy(TEST_DATA / "second_run_round_2_outline.json", workspace / "outline.json")
    result = build_deck("outline.json", "deck.pptx", workspace)
    assert result.status == "failed" and len(result.problems) == len(EXPECTED_PROBLEMS), result.problems
    for expected in EXPECTED_PROBLEMS:
        assert any(problem.startswith(expected) for problem in result.problems), expected


def test_the_full_test_outline_follows_the_real_brief(workspace):
    shutil.copy(settings.WORKSPACE_FOLDER / settings.BRIEF_FILE_NAME, workspace)
    assert build_deck("outline.json", "deck.pptx", workspace).problems == []
