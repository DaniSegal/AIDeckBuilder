"""Does each level explain the mechanisms it is known for, by their names in the API?"""

import re

from deck_machine import settings
from deck_machine.slide_format import Outline


def check_level_names(outline: Outline) -> list[str]:
    problems = []
    for level, requirements in settings.REQUIRED_POINT_NAMES_BY_LEVEL.items():
        slides = [s for s in outline.slides if s.level == level and s.type not in ("title", "sources")]
        # A level without slides is already reported.
        if not slides:
            continue
        points = " ".join(point for slide in slides for point in slide.points or [])
        api_names = " ".join(name for slide in slides for name in slide.api_names or [])
        label = f"Level {level} ({settings.LEVEL_NAMES[level]})"
        for alternatives in requirements:
            wanted = " or ".join(alternatives)
            explained = [name for name in alternatives if _names(points, name)]
            if not explained:
                problems.append(
                    f"{label} does not explain {wanted}: add a point to its mechanism slide that names it "
                    "and says what it does"
                )
            elif level in settings.LEVELS_WITH_NAMED_API and not any(_names(api_names, n) for n in explained):
                problems.append(f"{label}: add {' or '.join(explained)} to api_names, by that exact name")
    return problems


def _names(text: str, name: str) -> bool:
    """The whole name: not a part of a longer one."""
    return re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", text) is not None
