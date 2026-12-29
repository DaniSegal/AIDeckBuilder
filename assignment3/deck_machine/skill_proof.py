"""Was the Skill used? Tracks what was read of SKILL.md and checks the one rule only it states."""

import hashlib
import re
from pathlib import Path

from deck_machine import settings
from deck_machine.slide_format import read_slides

# read_file shows every line with its number. A continued long line is numbered like 5.1.
SHOWN_LINE_PATTERN = re.compile(r"^ *(\d+)\t", re.MULTILINE)
NOT_LEVEL_CONTENT = {"title", "sources"}


class SkillReading:
    """Did the agent really see the whole SKILL.md? Counts the lines that were shown to it."""

    def __init__(self, skill_file: Path):
        content = skill_file.read_bytes()
        self.sha256 = hashlib.sha256(content).hexdigest()
        self.line_count = len(content.decode("utf-8").splitlines())
        self._shown_lines: set[int] = set()

    def note_shown_text(self, text: str):
        self._shown_lines.update(int(number) for number in SHOWN_LINE_PATTERN.findall(text))

    @property
    def is_complete(self) -> bool:
        return self._shown_lines.issuperset(range(1, self.line_count + 1))

    def describe_missing(self) -> str:
        missing = sorted(set(range(1, self.line_count + 1)) - self._shown_lines)
        return (
            f"Read the whole SKILL.md first: it has {self.line_count} lines and line {missing[0]} "
            f"was not read yet. Use read_file with limit=1000"
        )


def check_skill_proof(outline_file: Path | None, skill_reading: SkillReading) -> dict:
    """Never fails a build. Without a built outline, the rule is not followed."""
    titles = _find_last_title_of_each_level(outline_file) if outline_file else {}
    following = [
        level for level, title in titles.items() if title.startswith(settings.SKILL_PROOF_TITLE_START)
    ]
    return {
        "skill_read_whole": skill_reading.is_complete,
        "skill_sha256": skill_reading.sha256,
        "rule": f"the last slide of each level has a title starting with '{settings.SKILL_PROOF_TITLE_START}'",
        "levels_following_the_rule": sorted(following),
        "followed": sorted(following) == sorted(settings.LEVEL_NAMES),
    }


def _find_last_title_of_each_level(outline_file: Path) -> dict[int, str]:
    try:
        reading = read_slides(outline_file.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return {
        read.slide.level: read.slide.title
        for read in reading.slides
        if read.slide.level is not None and read.slide.type not in NOT_LEVEL_CONTENT
    }
