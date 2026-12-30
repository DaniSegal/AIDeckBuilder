"""Do the code slides follow the shared scenario that the brief orders?

These rules depend on the order, not on the deck format: a workspace without a brief has none of them.
"""

import ast
import json
from dataclasses import dataclass
from pathlib import Path

from deck_machine import settings
from deck_machine.input_use import list_set_names, reads_name
from deck_machine.slide_format import Outline, Slide, read_text_file


@dataclass(frozen=True)
class Scenario:
    tool_name: str | None = None
    level_4_file: str | None = None
    catalog_name: str | None = None
    catalog_ids: tuple[str, ...] = ()


def check_scenario(outline: Outline, numbers: list[int], scenario: Scenario) -> list[str]:
    code_slides = {slide.id: slide for slide in outline.slides if slide.type == "code"}
    tool_home = next((slide for slide in code_slides.values() if slide.level == 1 and slide.code), None)
    problems = []
    for number, slide in zip(numbers, outline.slides):
        if slide.type != "code" or not slide.code:
            continue
        found = [
            *(_check_tool_home(slide, scenario) if slide is tool_home else []),
            *_check_shared_tool(slide, code_slides, tool_home, scenario),
            *_check_level_4_file(slide, scenario),
        ]
        problems += [f"Slide {number} ('{slide.id}'): {problem}" for problem in found]
    return problems


def read_scenario(brief_file: Path) -> Scenario:
    if not brief_file.exists():
        return Scenario()
    try:
        shared = json.loads(read_text_file(brief_file, brief_file.name)).get("shared_scenario", {})
        signature = shared.get("tool_signature", "")
        tool_name = signature.split("(")[0].strip() or None
        catalog_ids = tuple(shared.get("catalog", {}))
        return Scenario(tool_name, shared.get("level_4_file"), shared.get("catalog_name"), catalog_ids)
    except (json.JSONDecodeError, AttributeError):
        raise ValueError(f"{brief_file.name} is not a JSON object with a shared_scenario object") from None


def _check_tool_home(slide: Slide, scenario: Scenario) -> list[str]:
    """The first code slide of level 1 is where the shared tool is defined."""
    name = scenario.tool_name
    tree = _read_code(slide.code)
    if not name or tree is None or _defines_tool(tree, name):
        return []
    catalog = f" that reads {scenario.catalog_name}" if scenario.catalog_name else ""
    return [f"this code must define {name} with @tool{catalog}: the later slides use it, so add it here"]


def _defines_tool(tree: ast.Module, name: str) -> bool:
    return any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
        and any(_is_tool_decorator(decorator) for decorator in node.decorator_list)
        for node in tree.body
    )


def _check_shared_tool(
    slide: Slide, code_slides: dict[str, Slide], tool_home: Slide | None, scenario: Scenario
) -> list[str]:
    """Levels 2 and up build on the tool that an earlier slide defined."""
    name = scenario.tool_name
    tree = _read_code(slide.code)
    if not name or tree is None or (slide.level or 0) < 2:
        return []
    if _defines(tree, name):
        return [f"the code defines {name} again: remove that and use the {name} of the slide in depends_on"]
    problems = [
        f"delete the tool {wrapper}: {name} already is that tool, so pass tools=[{name}]"
        for wrapper in _find_wrapping_tools(tree, scenario)
    ]
    if not problems and not reads_name(tree, name):
        problems.append(
            f"the code does not use {name}, the shared tool of the scenario: call it or pass tools=[{name}]"
        )
    if not _is_defined_earlier(slide, code_slides, tool_home, name):
        problems.append(
            f"depends_on does not lead to a code slide that defines {name}: set it to the first code "
            "slide of level 1"
        )
    return problems


def _find_wrapping_tools(tree: ast.Module, scenario: Scenario) -> list[str]:
    """Other tools that only do again what the shared tool does."""
    shared_names = [name for name in (scenario.tool_name, scenario.catalog_name) if name]
    return [
        function.name
        for function in ast.walk(tree)
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
        and any(_is_tool_decorator(decorator) for decorator in function.decorator_list)
        and any(reads_name(statement, name) for statement in function.body for name in shared_names)
    ]


def _is_tool_decorator(decorator: ast.expr) -> bool:
    target = decorator.func if isinstance(decorator, ast.Call) else decorator
    return getattr(target, "id", getattr(target, "attr", None)) == "tool"


def _is_defined_earlier(
    slide: Slide, code_slides: dict[str, Slide], tool_home: Slide | None, name: str
) -> bool:
    """A chain that reaches the tool's home is right: a tool missing there is reported there."""
    seen = {slide.id}
    parent_id = slide.depends_on
    while parent_id and parent_id not in seen:
        # A slide that is not there is already reported.
        if parent_id not in code_slides:
            return True
        parent = code_slides[parent_id]
        tree = _read_code(parent.code or "")
        if parent is tool_home or tree is None or _defines(tree, name):
            return True
        seen.add(parent_id)
        parent_id = parent.depends_on
    return False


def _check_level_4_file(slide: Slide, scenario: Scenario) -> list[str]:
    file_name = scenario.level_4_file
    if not file_name or slide.level != settings.HIGHEST_LEVEL:
        return []
    problems = []
    if file_name not in f"{slide.code_input}\n{slide.code}":
        problems.append(
            f"the level {slide.level} task must write {file_name}: name it, for example "
            f'task = "Write {file_name}" in code_input'
        )
    if slide.expected_result and file_name not in slide.expected_result:
        problems.append(f"expected_result must show the file name {file_name} and a little of its content")
    return problems + _check_every_lab(slide, scenario.catalog_ids)


def _check_every_lab(slide: Slide, catalog_ids: tuple[str, ...]) -> list[str]:
    """The guide covers every lab, so the code must tell the agent which labs there are."""
    if not catalog_ids:
        return []
    problems = []
    named = f"{slide.code_input}\n{slide.code}"
    # A range such as "lab1 to lab4" names its two ends.
    if not all(lab in named for lab in (catalog_ids[0], catalog_ids[-1])):
        problems.append(
            "the agent cannot know which labs exist: name them in system_prompt, such as "
            f'"Cover {catalog_ids[0]} to {catalog_ids[-1]}."'
        )
    missing = [lab for lab in catalog_ids if slide.expected_result and lab not in slide.expected_result]
    if missing:
        problems.append(f"expected_result must show every lab: add {', '.join(missing)}")
    return problems


def _defines(tree: ast.Module, name: str) -> bool:
    return any(name in list_set_names(statement) for statement in tree.body)


def _read_code(code: str) -> ast.Module | None:
    try:
        return ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
