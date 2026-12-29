import json
import shutil
import socket
from pathlib import Path

import dotenv
import pytest

from deck_machine import settings
from deck_machine.slide_format import Outline, read_sources

TEST_DATA = Path(__file__).parent / "test_data"
SKILL_FILE = settings.WORKSPACE_FOLDER / settings.SKILL_PATH.lstrip("/")


@pytest.fixture(autouse=True)
def no_network_and_no_keys(monkeypatch, tmp_path):
    """No test can reach a real model: no connections, no key, no real .env file."""

    def refuse_to_connect(*arguments, **options):
        raise AssertionError("a test tried to use the network")

    for owner, name in (
        (socket.socket, "connect"), (socket.socket, "connect_ex"),
        (socket, "create_connection"), (socket, "getaddrinfo"),
    ):
        monkeypatch.setattr(owner, name, refuse_to_connect)
    for name in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "LANGSMITH_API_KEY", "LANGCHAIN_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    for name in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2"):
        monkeypatch.setenv(name, "false")

    def load_only_temporary_files(dotenv_path=None, *arguments, **options):
        if dotenv_path is None or not Path(dotenv_path).resolve().is_relative_to(tmp_path.resolve()):
            raise AssertionError("a test tried to load a real .env file")
        return False

    monkeypatch.setattr(dotenv, "load_dotenv", load_only_temporary_files)


@pytest.fixture
def full_outline() -> dict:
    """A 22 slide outline that passes every check. Test data only."""
    return json.loads((TEST_DATA / "full_test_outline.json").read_text(encoding="utf-8"))


@pytest.fixture
def design_sample() -> Outline:
    """One slide of each type. Test data only, too short for the deck checks."""
    return Outline.model_validate_json((TEST_DATA / "design_sample_outline.json").read_text(encoding="utf-8"))


@pytest.fixture
def sources():
    return read_sources(settings.WORKSPACE_FOLDER / settings.SOURCES_FILE_NAME)


@pytest.fixture
def workspace(tmp_path, full_outline) -> Path:
    folder = tmp_path / "workspace"
    folder.mkdir()
    shutil.copy(settings.WORKSPACE_FOLDER / settings.SOURCES_FILE_NAME, folder)
    (folder / "outline.json").write_text(json.dumps(full_outline, ensure_ascii=False), encoding="utf-8")
    return folder


@pytest.fixture
def agent_workspace(tmp_path) -> Path:
    """What the agent finds at the start of a run: the order, the notes and the Skill."""
    folder = tmp_path / "agent_workspace"
    folder.mkdir()
    for name in (settings.SOURCES_FILE_NAME, settings.BRIEF_FILE_NAME, settings.SOURCE_NOTES_FILE_NAME):
        shutil.copy(settings.WORKSPACE_FOLDER / name, folder)
    shutil.copytree(settings.WORKSPACE_FOLDER / "skills", folder / "skills")
    return folder


def find_slide(outline: dict, slide_id: str) -> dict:
    return next(slide for slide in outline["slides"] if slide["id"] == slide_id)
