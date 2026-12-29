"""Names a failure without quoting it: the text of an error can hold a key or a path of this computer."""

import re
import traceback
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent
# A code such as insufficient_quota. Anything longer or with other characters is not copied.
ERROR_CODE_PATTERN = re.compile(r"[A-Za-z0-9_.\-]{1,60}")


def describe_model_error(error: Exception) -> str:
    """The kind of error, and the status and code that the API gave."""
    code = getattr(error, "code", None)
    if not (isinstance(code, str) and ERROR_CODE_PATTERN.fullmatch(code)):
        code = None
    parts = (type(error).__name__, getattr(error, "status_code", None), code)
    return " ".join(str(part) for part in parts if part)


def describe_program_error(error: Exception) -> str:
    """The kind of error and where it was raised: the deepest line of this program, if there is one."""
    frames = traceback.extract_tb(error.__traceback__)
    if not frames:
        return type(error).__name__
    own = [frame for frame in frames if Path(frame.filename).resolve().parent == PROJECT_FOLDER]
    frame = (own or frames)[-1]
    return f"{type(error).__name__} in {Path(frame.filename).name} line {frame.lineno}"
