"""Records which files a run was made from, and recognises them after a checkout."""

import hashlib
from pathlib import Path


def hash_file(file_path: Path) -> str:
    return hashlib.sha256(file_path.read_bytes()).hexdigest()


def has_recorded_hash(file_path: Path, recorded: str | None) -> bool:
    """A checkout may change the line endings only, so both kinds are accepted."""
    content = file_path.read_bytes()
    unix = content.replace(b"\r\n", b"\n")
    variants = (content, unix, unix.replace(b"\n", b"\r\n"))
    return recorded in {hashlib.sha256(variant).hexdigest() for variant in variants}
