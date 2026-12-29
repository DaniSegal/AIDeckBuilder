"""Are the type annotations of code that will be run made of types only?

Pydantic, LangGraph and @tool run an annotation that is text as code, so text hidden in a
variable or a literal would run although nobody checked it.
"""

import ast

from deck_machine import settings

BUILT_IN_TYPE_NAMES = {"bool", "bytes", "dict", "float", "frozenset", "int", "list", "object", "set", "str", "tuple"}
# Imported names that are text, not types.
TEXT_CONSTANT_NAMES = {"START", "END"}


def find_text_types(tree: ast.Module) -> list[str]:
    """For the whole program of a slide: the code it continues, its input and its code."""
    type_names = _list_type_names(tree)
    problems = [
        f"the annotation '{ast.unparse(annotation)[:40]}' must be made of type names only, not of text or variables"
        for annotation in _list_annotations(tree)
        if not _is_type(annotation, type_names)
    ]
    if _uses_typed_dict_as_a_value(tree):
        problems.append("use TypedDict only as the base of a class: class State(TypedDict)")
    return problems


def _list_annotations(tree: ast.Module):
    for node in ast.walk(tree):
        if isinstance(node, (ast.arg, ast.AnnAssign)) and node.annotation:
            yield node.annotation
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns:
            yield node.returns


def _list_type_names(tree: ast.Module) -> set[str]:
    """Built-in types, imported names and classes, without any name the code also uses for a value."""
    imported, classes, values = set(), set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            imported |= {alias.asname or alias.name for alias in node.names if alias.name not in TEXT_CONSTANT_NAMES}
        elif isinstance(node, ast.ClassDef):
            classes.add(node.name)
        elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            values.add(node.id)
        elif isinstance(node, ast.arg):
            values.add(node.arg)
        else:
            values |= set(list_defined_names(node))
    return (BUILT_IN_TYPE_NAMES | imported | classes) - values


def list_defined_names(node: ast.AST) -> list[str]:
    """Names that a statement gives to something, apart from plain assignment and parameters."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
        return [node.name] if node.name else []
    if isinstance(node, ast.MatchMapping):
        return [node.rest] if node.rest else []
    return []


def _is_type(node: ast.AST, type_names: set[str]) -> bool:
    if isinstance(node, ast.Name):
        return node.id in type_names
    if isinstance(node, ast.Constant):
        return node.value is None or node.value is Ellipsis
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return _is_type(node.left, type_names) and _is_type(node.right, type_names)
    if isinstance(node, (ast.Tuple, ast.List)):
        return all(_is_type(item, type_names) for item in node.elts)
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id in type_names:
        return _is_type_argument(node.value.id, node.slice, type_names)
    return False


def _is_type_argument(generic: str, argument: ast.AST, type_names: set[str]) -> bool:
    """Literal holds values, and Annotated holds a type and then notes about it. Neither is run."""
    parts = argument.elts if isinstance(argument, ast.Tuple) else [argument]
    if generic == "Literal":
        return all(isinstance(part, ast.Constant) for part in parts)
    if generic == "Annotated":
        return _is_type(parts[0], type_names)
    return _is_type(argument, type_names)


def _uses_typed_dict_as_a_value(tree: ast.Module) -> bool:
    """Called, or kept under another name, it builds a type from text without a class statement."""
    bases = {id(base) for node in ast.walk(tree) if isinstance(node, ast.ClassDef) for base in node.bases}
    for node in ast.walk(tree):
        if isinstance(node, ast.alias) and node.name == "TypedDict" and node.asname:
            return True
        if isinstance(node, ast.Name) and node.id == "TypedDict" and id(node) not in bases:
            return True
    return False
