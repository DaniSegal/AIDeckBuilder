"""The first outline of a real run whose fix rounds were then lost to broken JSON."""

import shutil

from conftest import TEST_DATA

from deck_machine import settings
from deck_machine.powerpoint_builder import build_deck

# Each problem starts and ends like this, in any order.
EXPECTED_PROBLEMS = (
    ("Slide 5 ('l1_code'): code_input sets lab_id", 'delete this line from code: lab_id = "lab2"'),
    ("Slide 11 ('l3_code'): delete the tool find_lab_tool", "so pass tools=[find_lab]"),
    ("Slide 14 ('l4_code'): a line of code is too long (63 characters", "'agent.invoke({\"messages\": [{\"r...'"),
    ("Slide 14 ('l4_code'): code_input sets task", 'delete this line from code: task = "Write study_guide.md"'),
    ("Slide 14 ('l4_code'): the code does not use find_lab", "pass tools=[find_lab]"),
    ("Level 1 (אבני בניין) is missing a code slide that calls ChatOpenAI and bind_tools", "describes for this"),
    ("Level 2 (תזמור) is missing a code slide that calls add_conditional_edges", "describes for this"),
    ("Level 2 (תזמור) does not explain add_edge", "what it does"),
    ("Level 3 (סוכן) does not explain ModelCallLimitMiddleware or InMemorySaver", "what it does"),
    ("Level 4 (מסגרת עבודה לסוכן) does not explain task", "what it does"),
    ("Slide 14 ('l4_code'): the agent cannot know which labs exist", "lab1 to lab4.\""),
    ("Slide 14 ('l4_code'): expected_result must show every lab: add ", "lab3, lab4"),
)


def test_the_first_build_says_what_to_delete(workspace):
    shutil.copy(settings.WORKSPACE_FOLDER / settings.BRIEF_FILE_NAME, workspace)
    shutil.copy(TEST_DATA / "third_run_round_1_outline.json", workspace / "outline.json")
    problems = build_deck("outline.json", "deck.pptx", workspace).problems
    assert len(problems) == len(EXPECTED_PROBLEMS), problems
    for start, end in EXPECTED_PROBLEMS:
        assert any(p.startswith(start) and p.endswith(end) for p in problems), (start, problems)
