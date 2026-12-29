"""May this code be shown and run? Reads the code without running it."""

import ast
import importlib

from deck_machine import settings
from deck_machine.type_safety import find_text_types, list_defined_names

FORBIDDEN_NAMES = {
    "open", "exec", "eval", "compile", "getattr", "setattr", "delattr", "globals", "locals", "vars",
    "input", "breakpoint", "help", "exit", "quit", "memoryview",
    # With three arguments it makes a class from a dictionary, past every check of the code.
    "type",
}
# Attributes that lead from an ordinary object to the running program.
FORBIDDEN_ATTRIBUTES = {"format", "format_map", "mro"}
FORBIDDEN_ATTRIBUTE_STARTS = ("_", "gi_", "f_", "cr_", "ag_", "tb_", "co_")
# Other names with "__" change how Python treats an object, for example __class_getitem__.
ALLOWED_SPECIAL_DEFINITIONS = {"__init__", "__post_init__"}


def find_unsafe_code(code: str, field: str) -> list[str]:
    """For code that will be run: only listed imports, and no way around them."""
    tree = _read_code(code)
    if tree is None:
        return [f"{field} of a measured slide must be Python lines, for example: lab_id = \"lab2\""]
    unused = [node for node in ast.walk(tree) if _is_refused_unused_import(node, tree)]
    problems = [problem for node in ast.walk(tree) if node not in unused for problem in _check_node(node)]
    return [
        f"delete this line from {field}: {ast.unparse(node)} (the code does not use it) and keep the rest"
        for node in unused
    ] + _explain_refusals(problems, field)


def find_unsafe_types(program: str) -> list[str]:
    """For the whole program that will be run, because a type may be defined in the code it continues."""
    tree = _read_code(program)
    return _explain_refusals(find_text_types(tree), "code") if tree else []


def _explain_refusals(problems: list[str], field: str) -> list[str]:
    return [
        f"{field} cannot be run: {problem}. Change it so that it can run; mark the slide "
        "'illustration' only if the code truly needs a model"
        for problem in problems
    ]


def find_missing_imports(code: str) -> list[str]:
    """For every code slide, run or not: an invented package or name is caught here."""
    tree = _read_code(code)
    if tree is None:
        return []
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            problems += _check_from_import(node)
        elif isinstance(node, ast.Import):
            problems += [p for alias in node.names for p in _check_module(alias.name)]
    return problems


def is_python(code: str) -> bool:
    return _read_code(code) is not None


def _read_code(code: str) -> ast.Module | None:
    try:
        return ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None


def _is_refused_unused_import(node: ast.AST, tree: ast.Module) -> bool:
    """Removing such a line is the whole fix, so the advice can say exactly that."""
    if not isinstance(node, (ast.Import, ast.ImportFrom)) or not _check_node(node):
        return False
    imported = {(alias.asname or alias.name).split(".")[0] for alias in node.names}
    read = {name.id for name in ast.walk(tree) if isinstance(name, ast.Name)}
    return "*" not in imported and not imported & read


def _check_node(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Import):
        return ["use 'from package import name' only"]
    if isinstance(node, ast.ImportFrom):
        allowed = settings.RUNNABLE_IMPORTS.get(node.module, set()) if node.level == 0 else set()
        return [
            f"'from {node.module} import {alias.name}' is not on the list of imports for measured code"
            for alias in node.names
            if alias.name not in allowed or (alias.asname or "").startswith("_")
        ]
    if isinstance(node, ast.Name) and (node.id in FORBIDDEN_NAMES or node.id.startswith("__")):
        return [f"'{node.id}' is not allowed"]
    if private := [name for name in list_defined_names(node) if _is_special_name(name)]:
        return [f"defining '{private[0]}' is not allowed"]
    if isinstance(node, ast.Attribute) and (
        node.attr in FORBIDDEN_ATTRIBUTES or node.attr.startswith(FORBIDDEN_ATTRIBUTE_STARTS)
    ):
        return [f"the attribute '{node.attr}' is not allowed"]
    if isinstance(node, ast.MatchClass) and any(name.startswith("_") for name in node.kwd_attrs):
        return ["private attributes are not allowed"]
    return []


def _is_special_name(name: str) -> bool:
    return name.startswith("__") and name not in ALLOWED_SPECIAL_DEFINITIONS


def _check_from_import(node: ast.ImportFrom) -> list[str]:
    if node.level or not node.module:
        return ["relative imports are not allowed"]
    if private := [alias.name for alias in node.names if alias.name.startswith("_")]:
        return [f"'{private[0]}' is private and may not be imported"]
    problems = _check_module(node.module)
    if problems:
        return problems
    module = importlib.import_module(node.module)
    return [
        f"'from {node.module} import {alias.name}': the installed library has no '{alias.name}'"
        for alias in node.names
        if alias.name != "*" and not _has_name(module, alias.name)
    ]


def _check_module(name: str) -> list[str]:
    # Checked before importing, because importing a module such as '__main__' runs it.
    if any(part.startswith("_") for part in name.split(".")):
        return [f"'{name}' is private and may not be imported"]
    if name.split(".")[0] not in settings.CODE_SLIDE_PACKAGES:
        return [f"imports '{name}'; code slides may import only from {', '.join(settings.CODE_SLIDE_PACKAGES)}"]
    try:
        importlib.import_module(name)
    except Exception:  # a library module can fail to import in many ways
        return [f"the module '{name}' does not exist in the installed libraries"]
    return []


def _has_name(module, name: str) -> bool:
    try:
        if hasattr(module, name):
            return True
        importlib.import_module(f"{module.__name__}.{name}")
    except Exception:  # a lazy library attribute can fail in many ways
        return False
    return True
