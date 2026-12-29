"""Are the code examples true? Checks every code slide and really runs the measured ones.

A measured slide runs as blocks: for each slide in its depends_on chain, oldest first,
the Python lines of code_input and then the code. Only what the slide's own block prints
is compared with expected_result.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from deck_machine import settings
from deck_machine.example_safety import find_missing_imports, find_unsafe_code, find_unsafe_types, is_python
from deck_machine.slide_format import Outline, Slide

SANDBOX_SCRIPT = Path(__file__).resolve().parent / "example_sandbox.py"


def check_examples(outline: Outline, numbers: list[int] | None = None) -> list[str]:
    """Code is run only after it passed the safety check, including all the code it continues.

    The numbers are given when some slides of the deck could not be read.
    """
    problems = []
    earlier_code_slides = {}
    for number, slide in zip(numbers or range(1, len(outline.slides) + 1), outline.slides):
        if slide.type != "code":
            continue
        found = find_missing_imports(slide.code or "")
        if not found and slide.result_kind == "measured":
            found = _check_measured_slide(slide, earlier_code_slides)
        problems += [f"Slide {number} ('{slide.id}'): {problem}" for problem in found]
        earlier_code_slides[slide.id] = slide
    return problems


def run_code(blocks: list[str]) -> tuple[str, str | None]:
    """Runs the blocks in one separate process. Returns what the last block printed, and the error."""
    request = {
        "blocks": blocks,
        "output_limit": settings.MAXIMUM_EXAMPLE_OUTPUT_CHARACTERS,
        "imports": {name: sorted(names) for name, names in settings.RUNNABLE_IMPORTS.items()},
    }
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        try:
            process = subprocess.run(
                [sys.executable, "-I", "-B", "-X", "utf8", str(SANDBOX_SCRIPT)],
                input=json.dumps(request),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                cwd=folder,
                env=_make_minimal_environment(),
                timeout=settings.EXAMPLE_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return "", f"it did not finish within {settings.EXAMPLE_TIMEOUT_SECONDS} seconds"
    try:
        report = json.loads(process.stdout)
    except json.JSONDecodeError:
        return "", "the process that runs it stopped unexpectedly"
    return report["printed"], report["error"]


def _check_measured_slide(slide: Slide, earlier_code_slides: dict[str, Slide]) -> list[str]:
    chain = _list_chain(slide, earlier_code_slides)
    if any(part.result_kind == "illustration" for part in chain):
        return ["a measured slide can continue only measured code. Continue a measured slide or none"]
    # Missing or unreadable code is reported by the outline checks, and running without it would mislead.
    if not slide.code or (slide.depends_on and slide.depends_on not in earlier_code_slides):
        return []
    if not all(is_python(part.code or "") and is_python(part.code_input or "") for part in chain):
        return []
    unsafe = _find_unsafe_parts(slide)
    if unsafe:
        return unsafe
    # A problem in the code it continues is reported on that slide.
    if any(_find_unsafe_parts(part) for part in chain[:-1]):
        return []
    blocks = [f"{part.code_input or ''}\n{part.code or ''}" for part in chain]
    if unsafe := find_unsafe_types("\n".join(blocks)):
        return unsafe
    printed, error = run_code(blocks)
    if error:
        # With an empty code_input the error is most likely just the missing input.
        if any(not part.code_input for part in chain):
            return []
        return [f"the measured code fails when run: {error}"]
    if not slide.expected_result:
        return [f"the measured code prints '{_trim(printed)[:200]}': write exactly that in expected_result"]
    if _trim(printed) != _trim(slide.expected_result):
        return [
            f"the measured code prints '{_trim(printed)[:200]}' but expected_result is "
            f"'{_trim(slide.expected_result)}'"
        ]
    return []


def _find_unsafe_parts(slide: Slide) -> list[str]:
    return find_unsafe_code(slide.code_input or "", "code_input") + find_unsafe_code(slide.code or "", "code")


def _list_chain(slide: Slide, earlier_code_slides: dict[str, Slide]) -> list[Slide]:
    """The slide and everything it continues, oldest first."""
    chain = [slide]
    while chain[0].depends_on in earlier_code_slides:
        parent = earlier_code_slides[chain[0].depends_on]
        if parent in chain:
            break
        chain.insert(0, parent)
    return chain


def _make_minimal_environment() -> dict[str, str]:
    """No keys or settings of this computer. Windows cannot start Python without SYSTEMROOT."""
    return {name: os.environ[name] for name in ("SYSTEMROOT",) if name in os.environ}


def _trim(text: str) -> str:
    """Trailing whitespace is the only difference that does not count."""
    return "\n".join(line.rstrip() for line in text.rstrip().split("\n"))
