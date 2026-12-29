"""Does the code really use what its input panel shows?"""

import ast

FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


def find_ignored_inputs(code_input: str, code: str) -> list[str]:
    """Every name set in code_input must be read by the code before the code sets it again."""
    try:
        input_tree, code_tree = ast.parse(code_input), ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []  # reported by the syntax check
    names = dict.fromkeys(name for statement in input_tree.body for name in list_set_names(statement))
    input_lines = {ast.dump(statement) for statement in input_tree.body}
    return [problem for name in names for problem in _check_use(name, code, code_tree.body, input_lines)]


def reads_name(node: ast.AST, name: str) -> bool:
    """A function that has its own variable of this name does not read the outer one."""
    if isinstance(node, ast.Name):
        return node.id == name and isinstance(node.ctx, ast.Load)
    if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
        return True
    children = ast.iter_child_nodes(node)
    if isinstance(node, FUNCTION_NODES) and name in _list_local_names(node):
        children = [*node.args.defaults, *getattr(node, "decorator_list", [])]
    return any(reads_name(child, name) for child in children)


def list_set_names(statement: ast.AST) -> list[str]:
    """The names a statement sets where it stands, not inside the functions and classes it holds."""
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [statement.name]
    if isinstance(statement, ast.Lambda):
        return []
    if isinstance(statement, ast.Name):
        return [statement.id] if isinstance(statement.ctx, ast.Store) else []
    return [name for child in ast.iter_child_nodes(statement) for name in list_set_names(child)]


def _check_use(name: str, code: str, statements: list[ast.stmt], input_lines: set[str]) -> list[str]:
    for statement in statements:
        if reads_name(statement, name):
            return []
        if name in list_set_names(statement):
            advice = _advise(name, code, statement, input_lines)
            return [
                f"code_input sets {name}, but the code sets {name} again before reading it, so the input "
                f"is ignored: {advice}"
            ]
    return [
        f"code_input sets {name}, but the code never reads it: use {name} where the code writes the "
        "value itself, or remove it from code_input"
    ]


def _advise(name: str, code: str, statement: ast.stmt, input_lines: set[str]) -> str:
    if ast.dump(statement) in input_lines:
        return f"delete this line from code: {ast.get_source_segment(code, statement)}"
    if isinstance(statement, ast.Assign) and isinstance(statement.value, ast.Dict):
        return (
            "give the new value another name, for example "
            f'message = {{"role": "user", "content": {name}}}'
        )
    return f"delete that line from code, or give the new value another name than {name}"


def _list_local_names(function: ast.AST) -> set[str]:
    arguments = function.args
    every_argument = [
        *arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs, arguments.vararg, arguments.kwarg
    ]
    body = function.body if isinstance(function.body, list) else [function.body]
    shared = {name for node in body if isinstance(node, ast.Global) for name in node.names}
    set_inside = {name for statement in body for name in list_set_names(statement)}
    return ({argument.arg for argument in every_argument if argument} | set_inside) - shared
