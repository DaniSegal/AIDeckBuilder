"""The outline format: what every slide must contain, and the list of approved sources."""

import json
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

SlideType = Literal["title", "explanation", "code", "table", "diagram", "sources"]
Topic = Literal[
    "opening", "goals", "architecture", "comparison", "creation_process", "summary", "sources"
]
ResultKind = Literal["measured", "illustration"]
# Spaces around an id are never part of it.
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

FIELDS_OF_EVERY_SLIDE = {"id", "type", "title", "level", "topic", "speaker_notes", "source_ids"}
REQUIRED_FIELDS_BY_TYPE = {
    "title": set(),
    "explanation": {"points"},
    "code": {"code", "depends_on", "code_input", "expected_result", "result_kind"},
    "table": {"table_header", "table_rows"},
    "diagram": {"boxes"},
    "sources": set(),
}
OPTIONAL_FIELDS_BY_TYPE = {
    "title": {"points"},
    "explanation": {"api_names", "limitation", "use_case"},
    "code": set(),
    "table": set(),
    "diagram": {"points"},
    "sources": set(),
}
# A code slide may stand alone, so null is a real answer for this field.
FIELDS_THAT_MAY_BE_NULL = {"depends_on"}


class Slide(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Identifier
    type: SlideType
    title: str = Field(min_length=1)
    level: Literal[1, 2, 3, 4] | None = None
    topic: Topic | None = None
    speaker_notes: str = Field(min_length=1)
    source_ids: list[Identifier] = Field(min_length=1)

    points: list[str] | None = None
    api_names: list[str] | None = None
    limitation: str | None = None
    use_case: str | None = None

    code: str | None = None
    depends_on: Identifier | None = None
    code_input: str | None = None
    expected_result: str | None = None
    result_kind: ResultKind | None = None

    table_header: list[str] | None = None
    table_rows: list[list[str]] | None = None

    boxes: list[str] | None = None

    @model_validator(mode="after")
    def check_fields_match_the_type(self):
        problems = [*self._find_level_problems(), *self._find_field_problems()]
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def _find_level_problems(self) -> list[str]:
        if (self.level is None) == (self.topic is None):
            return ["give exactly one of 'level' or 'topic'"]
        return []

    def _find_field_problems(self) -> list[str]:
        required = REQUIRED_FIELDS_BY_TYPE[self.type]
        allowed = FIELDS_OF_EVERY_SLIDE | required | OPTIONAL_FIELDS_BY_TYPE[self.type]
        missing = [
            f"missing field '{name}' (required on {_add_article(self.type)} slide)"
            for name in sorted(required)
            if not self._has_value(name)
        ]
        unexpected = [
            f"field '{name}' is not allowed on {_add_article(self.type)} slide"
            for name in sorted(self.model_fields_set - allowed)
            if getattr(self, name) is not None
        ]
        return missing + unexpected

    def _has_value(self, name: str) -> bool:
        if name in FIELDS_THAT_MAY_BE_NULL:
            return name in self.model_fields_set
        return getattr(self, name) not in (None, "", [])


class Outline(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slides: list[Slide] = Field(min_length=1)


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Identifier
    title: str = Field(min_length=1)
    url: str = Field(pattern=r"^https://")
    type: Literal["course_code", "course_skill", "official_docs"]
    checked_date: date


def parse_outline(text: str) -> Outline:
    """Raises ValueError whose arguments are one readable message per problem."""
    content = _parse_json(text, "The outline")
    try:
        return Outline.model_validate(content)
    except ValidationError as error:
        raise ValueError(*(_describe_outline_error(e, content) for e in error.errors())) from None


def parse_readable_slides(text: str) -> tuple[list[tuple[int, Slide]], set[str]]:
    """The numbered slides that have no format error, and the ids of those that do."""
    try:
        content = _parse_json(text, "The outline")
    except ValueError:
        return [], set()
    entries = content.get("slides") if isinstance(content, dict) else None
    readable, unread_ids = [], set()
    for number, entry in enumerate(entries if isinstance(entries, list) else [], start=1):
        try:
            readable.append((number, Slide.model_validate(entry)))
        except ValidationError:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                unread_ids.add(entry["id"])
    return readable, unread_ids


def read_text_file(path: Path, name: str) -> str:
    """Raises ValueError with a message that does not reveal where the workspace is."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise ValueError(f"{name} was not found") from None
    except UnicodeDecodeError:
        raise ValueError(f"{name} is not UTF-8 text; save it with UTF-8 encoding") from None
    except OSError:
        raise ValueError(f"{name} cannot be read; check that it is a file and its name is not too long") from None


def read_sources(path: Path) -> dict[str, Source]:
    content = _parse_json(read_text_file(path, path.name), path.name)
    if not isinstance(content, list):
        raise ValueError(f"{path.name} must hold a list of sources")
    sources = {}
    problems = []
    for number, entry in enumerate(content, start=1):
        name = f"{path.name} entry {number}{_quote_id(entry)}"
        try:
            source = Source.model_validate(entry)
        except ValidationError as error:
            problems += [f"{name}: {_join_location(e['loc'])}{e['msg']}" for e in error.errors()]
            continue
        if source.id in sources:
            problems.append(f"{name}: the id is already used by an earlier entry")
        sources[source.id] = source
    if problems:
        raise ValueError(*problems)
    return sources


def _parse_json(text: str, what: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"{what} is not valid JSON: line {error.lineno}, {error.msg}") from None
    except (RecursionError, ValueError):
        raise ValueError(f"{what} is not valid JSON: it is nested too deeply or holds a huge number") from None


def _describe_outline_error(details: dict, content) -> str:
    location = list(details["loc"])
    message = details["msg"].removeprefix("Value error, ")
    if location[:1] != ["slides"] or len(location) < 2:
        return f"Outline {_join_location(location) or 'file: '}{message}"
    number = location[1] + 1
    name = f"Slide {number}{_quote_id(content['slides'][location[1]])}"
    return f"{name}: {_join_location(location[2:])}{message}"


def _join_location(location) -> str:
    return f"{'.'.join(map(str, location))}: " if location else ""


def _quote_id(entry) -> str:
    entry_id = entry.get("id") if isinstance(entry, dict) else None
    return f" ('{entry_id}')" if entry_id else ""


def _add_article(word: str) -> str:
    return f"{'an' if word[0] in 'aeiou' else 'a'} {word}"
