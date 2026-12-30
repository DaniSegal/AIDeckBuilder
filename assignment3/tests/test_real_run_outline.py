"""The outline of the first round of a real run. Its problems must all be reported by the first build."""

import shutil

from conftest import TEST_DATA

from deck_machine.powerpoint_builder import build_deck

UNLISTED_SOURCES = (
    "docs_agents, docs_backends, docs_deep_agents, docs_graph_api, docs_python_pptx, docs_skills, docs_tools"
)
# The start of each problem, in any order.
EXPECTED_PROBLEMS = (
    "Slide 2 ('goals'): too few points (3, at least 4)",
    "Slide 3 ('architecture'): too few points (0, at least 2)",
    "Slide 5 ('l1_code'): code_input is empty: write ",
    "Slide 5 ('l1_code'): expected_result is empty: write what the code prints",
    "Slide 5 ('l1_code'): code has 26 lines, limit 16 (and 62 characters per line): remove ",
    "Slide 8 ('l2_code'): a measured slide can continue only measured code",
    "Slide 11 ('l3_code'): a line of code is too long (76 characters, limit 62; at most 16 lines)",
    "Slide 14 ('l4_code'): code_input is empty: write ",
    "Slide 14 ('l4_code'): expected_result is empty: write what the code prints",
    "Slide 14 ('l4_code'): a line of code is too long (73 characters, limit 62; at most 16 lines)",
    "Level 1 (אבני בניין) is missing a measured code example",
    f"Sources used but not listed on a sources slide: {UNLISTED_SOURCES}. Add them",
    "Level 2 (תזמור) is missing a code slide that calls add_conditional_edges",
    "Level 2 (תזמור) does not explain add_edge",
    "Level 2 (תזמור) does not explain add_conditional_edges",
    "Level 3 (סוכן) does not explain ModelCallLimitMiddleware or InMemorySaver",
    "Level 4 (מסגרת עבודה לסוכן) does not explain task",
)


def test_the_first_build_reports_every_problem_and_nothing_else(workspace):
    shutil.copy(TEST_DATA / "real_run_round_1_outline.json", workspace / "outline.json")
    result = build_deck("outline.json", "deck.pptx", workspace)
    assert result.status == "failed" and len(result.problems) == len(EXPECTED_PROBLEMS)
    for expected in EXPECTED_PROBLEMS:
        assert any(problem.startswith(expected) for problem in result.problems), expected
