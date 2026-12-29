"""Which text goes into which named shape of a slide.

The templates write these texts, and the file check reads them back and compares.
"""

import re

from deck_machine import settings
from deck_machine.slide_format import Slide, Source
from deck_machine.text_direction import contains_hebrew


def list_shape_texts(
    content: Slide, sources: dict[str, Source], slide_numbers: dict[str, int]
) -> dict[str, list[str]]:
    """Shape name -> its lines. A table lists its cells row by row. The title is separate."""
    texts = {"slide number": [str(slide_numbers[content.id])]}
    if content.level:
        texts["level tag"] = [f"רמה {content.level} · {settings.LEVEL_NAMES[content.level]}"]
    if content.points:
        texts["subtitle" if content.type == "title" else "points"] = content.points
    texts.update({name: [text] for name, text in list_callouts(content)})
    if content.type == "code":
        texts.update(_list_code_texts(content, slide_numbers))
    if content.type == "table":
        texts["table"] = [cell for row in [content.table_header, *content.table_rows] for cell in row]
    if content.type == "diagram":
        texts.update({f"box {number}": [text] for number, text in enumerate(content.boxes, start=1)})
    if content.type == "sources":
        texts["sources"] = [
            line for i in content.source_ids for line in (sources[i].title, shorten_address(sources[i].url))
        ]
    return texts


def list_callouts(content: Slide) -> list[tuple[str, str]]:
    callouts = [
        ("api_names", settings.API_NAMES_LABEL, ", ".join(content.api_names or [])),
        ("limitation", settings.LIMITATION_LABEL, content.limitation),
        ("use_case", settings.USE_CASE_LABEL, content.use_case),
    ]
    return [(name, f"{label}: {text}") for name, label, text in callouts if text]


def describe_code(code_origin: str, depends_number: int | None) -> str:
    note = f"{settings.CODE_ORIGIN_LABEL}: {settings.CODE_ORIGIN_LABELS[code_origin]}"
    if depends_number is None:
        return note
    return f"{note} · ממשיך את הקוד משקופית {depends_number}"


def shorten_address(url: str) -> str:
    """The visible text only. The link itself keeps the full address."""
    address = url.removeprefix("https://")
    return re.sub(r"/blob/([0-9a-f]{7})[0-9a-f]{33}/", r"/blob/\1/", address)


def is_shown_as_code(name: str, text: str) -> bool:
    """Code always is. An input or a result is, unless it is written in Hebrew."""
    return name == "code" or (name in ("code_input", "expected_result") and not contains_hebrew(text))


def split_lines(block: str) -> list[str]:
    return block.rstrip("\n").split("\n")


def _list_code_texts(content: Slide, slide_numbers: dict[str, int]) -> dict[str, list[str]]:
    kind = settings.RESULT_KIND_LABELS[content.result_kind]
    texts = {
        "code": split_lines(content.code),
        "input label": [settings.CODE_INPUT_LABEL],
        "code_input": split_lines(content.code_input),
        "result label": [f"{settings.EXPECTED_RESULT_LABEL} · {kind}"],
        "expected_result": split_lines(content.expected_result),
    }
    depends_number = slide_numbers[content.depends_on] if content.depends_on else None
    texts["code note"] = [describe_code(content.code_origin, depends_number)]
    return texts
