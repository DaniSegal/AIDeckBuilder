import json
import shutil
from pathlib import Path

import pytest

from deck_machine import settings
from deck_machine.slide_format import Outline, read_sources

TEST_DATA = Path(__file__).parent / "test_data"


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


def find_slide(outline: dict, slide_id: str) -> dict:
    return next(slide for slide in outline["slides"] if slide["id"] == slide_id)
