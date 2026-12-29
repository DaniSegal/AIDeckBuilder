"""Two outlines of a real run in which clear problems were fixed the wrong way."""

import shutil

from conftest import TEST_DATA

from deck_machine import settings
from deck_machine.powerpoint_builder import build_deck


def list_problems(workspace, outline_file: str) -> list[str]:
    shutil.copy(settings.WORKSPACE_FOLDER / settings.BRIEF_FILE_NAME, workspace)
    shutil.copy(TEST_DATA / outline_file, workspace / "outline.json")
    return build_deck("outline.json", "deck.pptx", workspace).problems


def find_problem(problems: list[str], start: str) -> str:
    [problem] = [p for p in problems if p.startswith(start)]
    return problem


def test_an_unused_import_and_a_full_sources_slide_say_exactly_what_to_do(workspace):
    problems = list_problems(workspace, "fourth_run_round_1_outline.json")
    assert find_problem(problems, "Slide 5 ('l1_code')") == (
        "Slide 5 ('l1_code'): delete this line from code: from langchain_openai import ChatOpenAI "
        "(the code does not use it) and keep the rest"
    )
    sources = find_problem(problems, "Slide 22 ('sources'): too many source_ids (13, limit 6)")
    assert "keep these here (lab1, lab2, lab3, lab4, slide_kit, fleet_skill)" in sources
    assert "the rest (docs_tools, docs_graph_api, docs_agents, " in sources
    assert "Do not remove a source that another slide uses" in sources
    # Limits that the fit check covers were raised, so texts a few characters longer pass.
    assert not any("a point is too long" in p or "use_case is too long" in p for p in problems), problems


def test_a_tool_that_was_deleted_is_reported_where_it_belongs(workspace):
    problems = list_problems(workspace, "fourth_run_round_3_outline.json")
    assert find_problem(problems, "Slide 5 ('l1_code')") == (
        "Slide 5 ('l1_code'): this code must define find_lab with @tool that reads LAB_CATALOG: the later "
        "slides use it, so add it here"
    )
    assert not any("depends_on does not lead" in problem for problem in problems), problems
