"""The outline format: what every slide must contain, and the list of approved sources."""

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

SlideType = Literal["title", "explanation", "code", "table", "diagram", "sources"]
Topic = Literal[
    "opening", "goals", "architecture", "comparison", "creation_process", "summary", "sources"
]
ResultKind = Literal["measured", "illustration"]
CodeOrigin = Literal["source", "adapted", "new"]
# Spaces around an id are never part of it.
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

FIELDS_OF_EVERY_SLIDE = {"id", "type", "title", "level", "topic", "speaker_notes", "source_ids"}
REQUIRED_FIELDS_BY_TYPE = {
    "title": set(),
    "explanation": {"points"},
    "code": {"code", "code_origin", "depends_on", "code_input", "expected_result", "result_kind"},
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
# Written as a list with one string per line, so a small fix changes one short line of the file.
FIELDS_WRITTEN_AS_LINES = ("code", "code_input", "expected_result")
REQUIRED_FIELDS_OF_EVERY_SLIDE = {"title", "speaker_notes", "source_ids"}
# An empty text in one of these means that no choice was made.
CHOICE_FIELDS = {"level", "topic", "result_kind", "code_origin", "depends_on"}
# What to write, for a field that is missing or empty.
FIELD_HINTS = {
    "title": "write a short title",
    "speaker_notes": "write what the speaker adds to the slide",
    "source_ids": "name the sources that support the slide",
    "points": "write the points of the slide",
    "code": "write the code of this slide, a list with one string per line",
    "code_input": 'write the Python assignments that the code reads, for example question = "What is lab2 about?"',
    "expected_result": (
        "write what the code prints, or for an illustration what the answer would look like"
    ),
    "result_kind": 'write "measured" or "illustration"',
    "code_origin": 'write "source", "adapted" or "new"',
    "depends_on": "write the id of the code slide this one continues, or null",
    "table_header": "write the column names",
    "table_rows": "write the rows of the table",
    "boxes": "write the boxes of the diagram",
}


class Slide(BaseModel):
    """Only the types of the values are checked here, so an unfinished slide can still be checked whole.

    Which fields a slide needs is checked by find_shape_problems.
    """

    model_config = ConfigDict(extra="allow")

    id: Identifier
    type: SlideType
    title: str = ""
    level: Literal[1, 2, 3, 4] | None = None
    topic: Topic | None = None
    speaker_notes: str = ""
    source_ids: list[Identifier] = Field(default_factory=list)

    points: list[str] | None = None
    api_names: list[str] | None = None
    limitation: str | None = None
    use_case: str | None = None

    code: str | None = None
    depends_on: Identifier | None = None
    code_input: str | None = None
    expected_result: str | None = None
    result_kind: ResultKind | None = None
    code_origin: CodeOrigin | None = None

    table_header: list[str] | None = None
    table_rows: list[list[str]] | None = None

    boxes: list[str] | None = None

    @model_validator(mode="before")
    @classmethod
    def treat_empty_choices_as_not_chosen(cls, entry):
        if not isinstance(entry, dict):
            return entry
        return {name: None if name in CHOICE_FIELDS and value == "" else value for name, value in entry.items()}

    @field_validator(*FIELDS_WRITTEN_AS_LINES, mode="before")
    @classmethod
    def join_lines(cls, value):
        """The one place that turns the list form into text. A plain string is accepted too."""
        if not isinstance(value, list) or not all(isinstance(line, str) for line in value):
            return value
        for number, line in enumerate(value, start=1):
            if "\n" in line or "\r" in line:
                raise ValueError(f"item {number} of the list holds a line break: write each line as its own item")
        return "\n".join(value)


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


@dataclass
class ReadSlide:
    """A slide that could be read. A value of a wrong type was left out and is described."""

    number: int
    slide: Slide
    value_problems: list[str] = field(default_factory=list)
    unread_fields: frozenset[str] = frozenset()


@dataclass
class OutlineReading:
    slides: list[ReadSlide]
    slide_count: int
    # About the whole file and about slides that could not be read at all.
    problems: list[str]
    unread_ids: set[str]

    @property
    def is_complete(self) -> bool:
        return len(self.slides) == self.slide_count


def read_slides(text: str) -> OutlineReading:
    """Reads as much as can be read. Raises ValueError when there is no list of slides at all."""
    content = _parse_json(text, "The outline")
    entries = content.get("slides") if isinstance(content, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError('Outline: it must be {"slides": [ ... ]} with at least one slide')
    problems = [f"Outline {name}: this field is not allowed" for name in content if name != "slides"]
    reading = OutlineReading([], len(entries), problems, set())
    for number, entry in enumerate(entries, start=1):
        _read_slide(number, entry, reading)
    return reading


def list_required_fields(slide_type: str) -> set[str]:
    return REQUIRED_FIELDS_OF_EVERY_SLIDE | REQUIRED_FIELDS_BY_TYPE[slide_type]


def find_shape_problems(slide: Slide, unread_fields: frozenset[str] = frozenset()) -> list[str]:
    """Does the slide have the fields of its type, filled, and no others?"""
    return [
        *_find_level_problems(slide, unread_fields),
        *_find_unfilled_fields(slide, unread_fields),
        *_find_unexpected_fields(slide),
    ]


def _read_slide(number: int, entry, reading: OutlineReading):
    try:
        reading.slides.append(ReadSlide(number, Slide.model_validate(entry)))
        return
    except ValidationError as error:
        errors = error.errors()
    problems = [f"{_join_location(e['loc'])}{e['msg'].removeprefix('Value error, ')}" for e in errors]
    bad_fields = frozenset(e["loc"][0] for e in errors if e["loc"])
    if bad_fields and not bad_fields & {"id", "type"}:
        rest = {name: value for name, value in entry.items() if name not in bad_fields}
        reading.slides.append(ReadSlide(number, Slide.model_validate(rest), problems, bad_fields))
        return
    reading.problems.extend(f"Slide {number}{_quote_id(entry)}: {problem}" for problem in problems)
    if isinstance(entry, dict) and isinstance(entry.get("id"), str):
        reading.unread_ids.add(entry["id"])


def _find_level_problems(slide: Slide, unread_fields: frozenset[str]) -> list[str]:
    if (slide.level is None) != (slide.topic is None) or unread_fields & {"level", "topic"}:
        return []
    return ["give exactly one of 'level' or 'topic'"]


def _find_unfilled_fields(slide: Slide, unread_fields: frozenset[str]) -> list[str]:
    problems = []
    for name in sorted(list_required_fields(slide.type) - unread_fields):
        hint = f": {FIELD_HINTS[name]}"
        if name not in slide.model_fields_set:
            problems.append(f"missing field '{name}' (required on {_add_article(slide.type)} slide){hint}")
        elif name not in FIELDS_THAT_MAY_BE_NULL and _is_empty(getattr(slide, name)):
            problems.append(f"{name} is empty{hint}")
    return problems


def _is_empty(value) -> bool:
    return value is None or value == [] or (isinstance(value, str) and not value.strip())


def _find_unexpected_fields(slide: Slide) -> list[str]:
    allowed = FIELDS_OF_EVERY_SLIDE | REQUIRED_FIELDS_BY_TYPE[slide.type] | OPTIONAL_FIELDS_BY_TYPE[slide.type]
    return [
        f"field '{name}' is not allowed on {_add_article(slide.type)} slide"
        for name in sorted(slide.model_fields_set - allowed)
        if getattr(slide, name) is not None
    ]


def find_json_problem(text: str, what: str) -> str | None:
    try:
        _parse_json(text, what)
    except ValueError as error:
        return str(error)
    return None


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
        raise ValueError(
            f"{what} is not valid JSON: line {error.lineno}, column {error.colno}, {error.msg}, "
            f"near {_quote_around(text, error.pos)}"
        ) from None
    except (RecursionError, ValueError):
        raise ValueError(f"{what} is not valid JSON: it is nested too deeply or holds a huge number") from None


def _quote_around(text: str, position: int) -> str:
    nearby = text[max(0, position - 30):position + 30]
    # A broken character must not break saving or sending the message.
    readable = nearby.encode("utf-8", "backslashreplace").decode("utf-8")
    return "'" + readable.replace("\r", "").replace("\n", "\\n") + "'"


def _join_location(location) -> str:
    return f"{'.'.join(map(str, location))}: " if location else ""


def _quote_id(entry) -> str:
    entry_id = entry.get("id") if isinstance(entry, dict) else None
    return f" ('{entry_id}')" if entry_id else ""


def _add_article(word: str) -> str:
    return f"{'an' if word[0] in 'aeiou' else 'a'} {word}"
