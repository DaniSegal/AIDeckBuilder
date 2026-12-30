"""The files a person wrote for the agent: the Skill, the brief, the notes and the notebook."""

import ast
import json
import re
from pathlib import Path

import nbformat
import pytest
from conftest import SKILL_FILE

from deck_machine import settings
from deck_machine.example_runner import check_examples
from deck_machine.example_safety import find_missing_imports
from deck_machine.outline_checks import check_slides
from deck_machine.privacy_scan import find_private_content, find_private_kinds, list_published_files
from deck_machine.slide_format import Outline, read_sources

SKILL = SKILL_FILE.read_text(encoding="utf-8")
BRIEF = (settings.WORKSPACE_FOLDER / settings.BRIEF_FILE_NAME).read_text(encoding="utf-8")
NOTES = (settings.WORKSPACE_FOLDER / settings.SOURCE_NOTES_FILE_NAME).read_text(encoding="utf-8")
NOTEBOOK = Path(__file__).parent.parent / "assignment_03.ipynb"
STATED_LIMITS = (
    "MINIMUM_SLIDES", "MAXIMUM_SLIDES", "MINIMUM_CONTENT_SLIDES_PER_LEVEL", "MINIMUM_NOTES_WORDS",
    "MAXIMUM_NOTES_WORDS", "MAXIMUM_TITLE_CHARACTERS", "MAXIMUM_POINTS", "MAXIMUM_POINTS_ON_TITLE_SLIDE",
    "MINIMUM_POINTS_ON_EXPLANATION_SLIDE", "MINIMUM_POINTS_ON_GOALS_SLIDE",
    "MINIMUM_POINTS_ON_ARCHITECTURE_SLIDE",
    "MAXIMUM_POINTS_ON_DIAGRAM_SLIDE", "MAXIMUM_POINT_CHARACTERS", "MAXIMUM_CALLOUT_CHARACTERS",
    "MAXIMUM_API_NAMES_CHARACTERS", "MAXIMUM_CODE_LINES", "MAXIMUM_CODE_LINE_CHARACTERS",
    "MAXIMUM_CODE_INPUT_LINES", "MAXIMUM_EXPECTED_RESULT_LINES", "MAXIMUM_SIDE_PANEL_LINE_CHARACTERS",
    "MAXIMUM_TABLE_COLUMNS", "MAXIMUM_TABLE_ROWS", "MAXIMUM_TABLE_CELL_CHARACTERS", "MAXIMUM_DIAGRAM_BOXES",
    "MAXIMUM_DIAGRAM_BOX_CHARACTERS", "MAXIMUM_SOURCES_PER_SLIDE", "MAXIMUM_FIX_ROUNDS",
    "OPENING_TITLE_SIZE", "TITLE_SIZE", "TEXT_SIZE", "SMALL_TEXT_SIZE", "CODE_SIZE", "SMALL_CODE_SIZE",
    "MINIMUM_TEXT_SIZE", "MINIMUM_CODE_SIZE",
)


def read_skill_examples() -> Outline:
    slides = [json.loads(block) for block in re.findall(r"```json\n(.*?)```", SKILL, re.DOTALL)]
    return Outline.model_validate({"slides": slides})


def test_the_skill_states_the_same_limits_as_the_settings():
    stated = {name: int(value) for name, value in re.findall(r"^- ([A-Z_]+) = (\d+)", SKILL, re.MULTILINE)}
    assert stated == {name: getattr(settings, name) for name in STATED_LIMITS}


def test_the_display_rules_name_the_fonts_and_every_slide_type():
    rules = SKILL.split("## Display rules")[1].split("## Limits")[0]
    for name in (settings.TEXT_FONT, settings.CODE_FONT):
        assert name in rules
    for slide in read_skill_examples().slides:
        assert f"`{slide.type}`" in rules


def test_nothing_published_holds_private_content():
    project = NOTEBOOK.parent
    assert find_private_content(list_published_files(project), project) == []


def test_the_skill_has_its_name_and_description():
    header = SKILL.split("---")[1]
    assert f"name: {settings.SKILL_NAME}\n" in header and "description: " in header


def test_the_skill_names_every_allowed_package_and_import_module():
    for name in (*settings.CODE_SLIDE_PACKAGES, *settings.RUNNABLE_IMPORTS):
        assert f"`{name}`" in SKILL, name


def test_the_skill_shows_a_valid_slide_of_every_type():
    examples = read_skill_examples()
    assert {slide.type for slide in examples.slides} == {
        "title", "explanation", "code", "table", "diagram", "sources"
    }
    sources = read_sources(settings.WORKSPACE_FOLDER / settings.SOURCES_FILE_NAME)
    assert check_slides(examples, set(sources)) == []
    assert check_examples(examples) == []


def test_the_proof_rule_is_written_only_in_the_skill():
    assert settings.SKILL_PROOF_TITLE_START in SKILL
    assert settings.SKILL_PROOF_TITLE_START not in BRIEF + NOTES


def test_the_brief_orders_a_deck_that_the_checks_accept():
    brief = json.loads(BRIEF)
    sources = read_sources(settings.WORKSPACE_FOLDER / settings.SOURCES_FILE_NAME)
    assert brief["allowed_source_ids"] == list(sources)
    assert settings.MINIMUM_SLIDES <= brief["slide_count"] <= settings.MAXIMUM_SLIDES
    split = [value for value in brief["suggested_split"].values() if isinstance(value, int)]
    assert sum(split) == brief["slide_count"]


@pytest.mark.parametrize("code", re.findall(r"```python\n(.*?)```", NOTES, re.DOTALL))
def test_every_code_pattern_in_the_notes_uses_real_imports(code):
    ast.parse(code)
    assert find_missing_imports(code) == []


def test_the_notebook_was_run_without_paying_and_shows_nothing_private():
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    nbformat.validate(notebook)
    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert any("RUN_PAID_AGENT = False\n" in cell.source for cell in code_cells)
    for cell in code_cells:
        ast.parse(cell.source)
        assert cell.outputs and cell.execution_count
        # Only plain printed text: no errors, and no warnings, which quote library paths.
        assert all(output.output_type == "stream" and output.name == "stdout" for output in cell.outputs)
        assert find_private_kinds("".join(output.text for output in cell.outputs)) == []
