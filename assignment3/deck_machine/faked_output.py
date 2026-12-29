"""Does code print its own expected result instead of producing it?"""

import ast


def find_faked_prints(code: str, expected_result: str) -> list[str]:
    """A print of nothing but fixed text from expected_result only imitates a run."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []
    fixed_texts = _find_fixed_texts(tree)
    return [
        f"delete this line from code: {_quote_line(code, call)} (it prints fixed text from "
        "expected_result; show what the agent or the code really produced)"
        for call in ast.walk(tree)
        if _is_print(call) and _is_copied_from(call, fixed_texts, expected_result)
    ]


def _find_fixed_texts(tree: ast.Module) -> dict[str, str]:
    """Names that are set once, to fixed text. A name that is set again may hold a computed value."""
    set_counts: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) or isinstance(node, ast.arg):
            name = node.arg if isinstance(node, ast.arg) else node.id
            set_counts[name] = set_counts.get(name, 0) + 1
    fixed_texts: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        text = _read_fixed_text(node.value, fixed_texts)
        for target in node.targets:
            if text is not None and isinstance(target, ast.Name) and set_counts[target.id] == 1:
                fixed_texts[target.id] = text
    return fixed_texts


def _read_fixed_text(node: ast.expr, fixed_texts: dict[str, str]) -> str | None:
    """The text of an expression that needs no computed value, otherwise None."""
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.Name):
        return fixed_texts.get(node.id)
    if isinstance(node, ast.FormattedValue):
        return _read_fixed_text(node.value, fixed_texts)
    if isinstance(node, ast.JoinedStr):
        parts = [_read_fixed_text(part, fixed_texts) for part in node.values]
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        parts = [_read_fixed_text(part, fixed_texts) for part in (node.left, node.right)]
    else:
        return None
    return None if None in parts else "".join(parts)


def _is_print(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and getattr(node.func, "id", None) == "print"


def _is_copied_from(call: ast.Call, fixed_texts: dict[str, str], expected_result: str) -> bool:
    """One computed argument is enough: a label beside a computed value is fine."""
    texts = [_read_fixed_text(argument, fixed_texts) for argument in call.args]
    if None in texts:
        return False
    lines = [line.strip() for text in texts for line in text.split("\n") if line.strip()]
    return bool(lines) and all(line in expected_result for line in lines)


def _quote_line(code: str, call: ast.Call) -> str:
    return " ".join(ast.get_source_segment(code, call).split())
