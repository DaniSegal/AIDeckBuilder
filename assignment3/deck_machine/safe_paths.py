"""Blocks every file name or path that could reach outside the workspace."""

import re
from pathlib import Path, PureWindowsPath

from deck_machine import settings

FORBIDDEN_CHARACTERS = '<>:"/\\|?*'
RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
    *(f"COM{digit}" for digit in "0123456789¹²³"),
    *(f"LPT{digit}" for digit in "0123456789¹²³"),
}
INVISIBLE_PATTERN = re.compile(f"[\x00-\x1f\x7f-\x9f\ud800-\udfff{settings.INVISIBLE_CHARACTERS}]")


class UnsafePathError(ValueError):
    pass


def check_output_name(name: str) -> str:
    """Accepts a bare .pptx file name only."""
    if not isinstance(name, str):
        raise UnsafePathError("The output name must be text")
    problem = _find_name_problem(name)
    if problem:
        raise UnsafePathError(f"Output name {name[:60]!r} is not allowed: {problem}")
    return name


def resolve_inside_workspace(path: str | Path, workspace: Path) -> Path:
    """Relative paths are read from the workspace folder. Messages show the file name only."""
    if not isinstance(path, (str, Path)):
        raise UnsafePathError("The path must be text")
    text = str(path)
    shown = repr(PureWindowsPath(text).name[:60] or text[:60])
    # A network path is refused before resolving, because resolving it would contact the server.
    if not text.strip() or text.startswith(("\\\\", "//")) or _has_forbidden_part(text):
        raise UnsafePathError(f"Path {shown} is not allowed")
    try:
        workspace = workspace.resolve()
        resolved = (workspace / text).resolve()
    except (OSError, ValueError, RuntimeError):
        raise UnsafePathError(f"Path {shown} is not a usable path") from None
    if not resolved.is_relative_to(workspace):
        raise UnsafePathError(f"Path {shown} is outside the workspace folder")
    return resolved


def _has_forbidden_part(text: str) -> bool:
    """Catches 'C:file', hidden streams such as 'file::$DATA', invisible characters and Office lock files."""
    path = PureWindowsPath(text)
    if path.drive and not path.root:
        return True
    parts = path.parts[1:] if path.anchor else path.parts
    return any(":" in part or part.startswith("~$") or INVISIBLE_PATTERN.search(part) for part in parts)


def _find_name_problem(name: str) -> str | None:
    if not name or not name.strip():
        return "it is empty"
    if any(character in FORBIDDEN_CHARACTERS for character in name):
        return "it must be a file name only, without folders, drive letters or special characters"
    if INVISIBLE_PATTERN.search(name):
        return "it contains an invisible character"
    if ".." in name:
        return "it must not contain '..'"
    if name != name.strip() or name.endswith(".") or name.startswith("~$"):
        return "it must not start or end with a space, end with a dot or start with '~$'"
    if name.split(".")[0].rstrip().upper() in RESERVED_WINDOWS_NAMES:
        return "it is a reserved Windows name"
    if len(name) > settings.MAXIMUM_FILE_NAME_CHARACTERS:
        return f"it is longer than {settings.MAXIMUM_FILE_NAME_CHARACTERS} characters"
    if not name.lower().endswith(".pptx") or name.lower() == ".pptx":
        return "it must be a name ending in .pptx"
    return None
