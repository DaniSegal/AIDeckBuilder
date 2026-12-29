"""Runs example code in its own process. Started by example_runner.py, never imported by it.

Reads {"blocks", "imports", "output_limit"} as JSON and writes {"printed", "error"} as JSON.
It is the second lock: the code was already checked before it got here. Together they guard
against mistakes of a model and simple tricks. They do not make hostile code safe to run: the
process runs as the current user, without any limit of the operating system.
"""

import builtins
import contextlib
import importlib
import io
import json
import os
import sys
import sysconfig
import types

# The audit events an ordinary example still raises after its libraries were imported. All else is refused.
ALLOWED_EVENTS = {
    "exec", "compile", "import", "marshal.loads", "builtins.id", "object.__getattr__",
    "object.__setattr__", "object.__delattr__", "sys._getframe", "sys._getframemodulename",
    "code.__new__", "function.__new__", "_thread.start_new_thread", "time.sleep",
}
# Allowed only inside Python's own folders, because a late import of a library lists them.
FOLDER_LISTING_EVENTS = {"os.listdir", "os.scandir"}
WRITING_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
SAFE_BUILTINS = (
    "abs", "all", "any", "bool", "bytes", "chr", "classmethod", "dict", "divmod", "enumerate", "filter",
    "float", "frozenset", "hash", "hex", "int", "isinstance", "issubclass", "iter", "len", "list", "map",
    "max", "min", "next", "object", "ord", "pow", "print", "property", "range", "repr", "reversed",
    "round", "set", "slice", "sorted", "staticmethod", "str", "sum", "super", "tuple", "zip",
    "None", "True", "False", "NotImplemented", "Ellipsis", "__build_class__",
    "ArithmeticError", "AssertionError", "AttributeError", "Exception", "IndexError", "KeyError",
    "LookupError", "NotImplementedError", "RuntimeError", "StopIteration", "TypeError", "ValueError",
    "ZeroDivisionError",
)


class CappedText(io.StringIO):
    def __init__(self, limit: int):
        super().__init__()
        self.limit = limit

    def write(self, text):
        if self.tell() + len(text) > self.limit:
            raise RuntimeError(f"it prints more than {self.limit} characters")
        return super().write(text)


def main():
    request = json.load(sys.stdin)
    # Imported before the lock below, because importing a library reads its files.
    for name in request["imports"]:
        importlib.import_module(name)
    sys.addaudithook(block_outside_actions)
    printed = CappedText(request["output_limit"])
    error = None
    try:
        run_blocks(request["blocks"], request["imports"], printed, request["output_limit"])
    except BaseException as problem:  # whatever the example raises is reported, never shown as a trace
        error = f"{type(problem).__name__}: {str(problem)[:200]}"
    sys.__stdout__.write(json.dumps({"printed": printed.getvalue(), "error": error}))


def run_blocks(blocks: list[str], allowed_imports: dict, printed: CappedText, output_limit: int):
    """All blocks share one module. Only what the last block prints is kept."""
    module = types.ModuleType("example")
    sys.modules["example"] = module
    module.__dict__["__builtins__"] = make_builtins(allowed_imports)
    for number, block in enumerate(blocks, start=1):
        target = printed if number == len(blocks) else CappedText(output_limit)
        with contextlib.redirect_stdout(target):
            exec(compile(block, "example", "exec"), module.__dict__)


def make_builtins(allowed_imports: dict) -> dict:
    def import_listed(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name not in allowed_imports or not set(fromlist or ["*"]) <= set(allowed_imports[name]):
            raise ImportError(f"importing from '{name}' is not allowed")
        return builtins.__import__(name, globals, locals, fromlist, level)

    safe = {name: getattr(builtins, name) for name in SAFE_BUILTINS}
    safe["__import__"] = import_listed
    safe["__name__"] = "builtins"
    return safe


def block_outside_actions(event: str, arguments: tuple):
    """Refuses every audit event that an ordinary example does not need.

    Stops the network, other programs, most system calls, writing files and reading outside Python.
    It is not a security boundary: it sees only what Python reports, inside the same process.
    """
    if event == "open":
        if not is_library_read(*arguments[:3]):
            raise PermissionError("the code tried to use a file")
    elif event in FOLDER_LISTING_EVENTS:
        if not is_library_path(arguments[0]):
            raise PermissionError("the code tried to list a folder")
    elif event not in ALLOWED_EVENTS:
        raise PermissionError("the code tried to reach outside its process")


def is_library_read(path, mode, flags: int = 0) -> bool:
    """os.open gives no mode, only flags."""
    if isinstance(path, int):
        return True
    if mode is not None and any(letter in mode for letter in "wax+"):
        return False
    if isinstance(flags, int) and flags & WRITING_FLAGS:
        return False
    return is_library_path(path)


def is_library_path(path) -> bool:
    if path is None:
        return False
    roots = {sys.prefix, sys.base_prefix, *sysconfig.get_paths().values()}
    target = os.path.normcase(os.path.abspath(os.fsdecode(path)))
    return any(
        (target + os.sep).startswith(os.path.normcase(os.path.abspath(root)) + os.sep) for root in roots
    )


if __name__ == "__main__":
    main()
