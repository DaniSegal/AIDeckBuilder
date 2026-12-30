"""Does a file that will be published hold a key, an email address, a personal name or a local path?

A finding names the file and the kind only, never the found text.
"""

import getpass
import json
import re
import zipfile
from pathlib import Path

from deck_machine import settings

SECRET_PATTERN = re.compile(
    # OpenAI, LangSmith, GitHub, Google and AWS keys.
    r"(?<![A-Za-z])(?:sk-[A-Za-z0-9_-]{16,}|lsv2_[A-Za-z0-9_]{16,}|gh[pousr]_[A-Za-z0-9]{30,}"
    r"|github_pat_[A-Za-z0-9_]{20,}|AIza[A-Za-z0-9_-]{35}|(?:AKIA|ASIA)[A-Z0-9]{16})"
    r"|(?i:api[_-]?key|secret|password|token)[\"']?\s*[=:]\s*[\"'][A-Za-z0-9_/+\-]{16,}"
    r"|Bearer\s+[A-Za-z0-9._-]{20,}"
)
EMAIL_PATTERN = re.compile(r"(?<![\w.+-])[\w.+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}(?![\w-])")
# A drive letter with at least two names after it, or a home folder. Names of one letter are left out,
# so that "\n" and "\b" in program text are not read as folders.
FOLDER_NAME = r"[\w$~][\w .$~-]*[\w$~]"
PATH_PATTERN = re.compile(
    rf"(?<![A-Za-z0-9])[A-Za-z]:(?:\\+|/(?!/)){FOLDER_NAME}(?:\\+|/){FOLDER_NAME}"
    r"(?:(?:\\+|/)[\w .$~-]+)*"
    r"|/(?:home|Users)/[^/\s\"']+/"
)
# Account names that are ordinary words would be found everywhere.
COMMON_ACCOUNT_NAMES = {"user", "users", "admin", "owner", "runner", "guest"}
SHORTEST_NAME = 5
# The Info dictionary of a PDF: a name followed by a text in brackets.
PDF_METADATA_PATTERN = re.compile(rb"/(?:Author|Title|Subject|Keywords|Creator|Producer)\s*\(((?:\\.|[^\\)])*)\)")
# What is submitted besides the packed result. Listed one by one, so that no .env file is ever opened.
PUBLISHED_PATTERNS = (
    "*.md", "*.py", "*.ipynb", "*.txt", "*.ini", "deck_machine/*.py", "tests/*.py", "tests/test_data/*.json",
    "workspace/*.json", "workspace/*.md", "workspace/skills/*/*.md",
)


def list_published_files(project: Path) -> list[Path]:
    return sorted(path for pattern in PUBLISHED_PATTERNS for path in project.glob(pattern) if path.is_file())


def find_private_content(files: list[Path], folder: Path) -> list[str]:
    problems = []
    for file_path in files:
        shown = file_path.relative_to(folder).as_posix()
        problems += [f"{shown} holds {kind}" for kind in find_private_kinds(_read_texts(file_path))]
    return problems


def find_private_kinds(text: str) -> list[str]:
    names = [name for name in (getpass.getuser(), Path.home().name) if _is_telling_name(name)]
    allowed = {*settings.ALLOWED_FAKE_VALUES, *settings.PUBLIC_EMAIL_ADDRESSES}
    patterns = {
        "something that looks like a secret key": SECRET_PATTERN,
        "an email address": EMAIL_PATTERN,
        "a path of a computer's own folders": PATH_PATTERN,
    }
    kinds = [
        kind for kind, pattern in patterns.items()
        # Backslashes are doubled in program text, so they are compared as one forward slash.
        if any(re.sub(r"\\+", "/", match.group()) not in allowed for match in pattern.finditer(text))
    ]
    if any(name.lower() in text.lower() for name in names):
        kinds.append("the name of this computer's user")
    return kinds


def _is_telling_name(name: str) -> bool:
    return len(name) >= SHORTEST_NAME and name.lower() not in COMMON_ACCOUNT_NAMES


def _read_texts(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    if suffix == ".pptx":
        with zipfile.ZipFile(file_path) as package:
            parts = [name for name in package.namelist() if name.endswith((".xml", ".rels"))]
            return "\n".join(package.read(name).decode("utf-8", "replace") for name in parts)
    if suffix == ".pdf":
        return _read_pdf_metadata(file_path.read_bytes())
    text = file_path.read_bytes().decode("utf-8-sig", "replace")
    if suffix in (".json", ".ipynb"):
        return _read_json_texts(text)
    if suffix == ".jsonl":
        return "\n".join(_read_json_texts(line) for line in text.splitlines())
    return text


def _read_json_texts(text: str) -> str:
    """The texts as they are meant: in the raw JSON, "a:\\n" looks like a drive path.

    Broken JSON, such as the outline of a failed round, is read as it stands.
    """
    try:
        content = json.loads(text)
    except ValueError:
        return text
    return "\n".join(_walk_texts(content))


def _walk_texts(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        # A notebook keeps one text as a list of its lines.
        if all(isinstance(item, str) for item in value):
            yield "".join(value)
        for item in value:
            yield from _walk_texts(item)
    elif isinstance(value, dict):
        for name, item in value.items():
            # The name stays beside its value, so "api_key": "..." is still recognised.
            yield f'{name}: "{item}"' if isinstance(item, str) else str(name)
            yield from _walk_texts(item)


def _read_pdf_metadata(pdf: bytes) -> str:
    """The page texts are those of the deck, which is read as a file of its own."""
    metadata = [
        text[2:].decode("utf-16-be", "replace") if text.startswith(b"\xfe\xff") else text.decode("latin-1")
        for text in PDF_METADATA_PATTERN.findall(pdf)
    ]
    packets = re.findall(rb"<x:xmpmeta.*?</x:xmpmeta>", pdf, re.DOTALL)
    return "\n".join([*metadata, *(packet.decode("utf-8", "replace") for packet in packets)])
