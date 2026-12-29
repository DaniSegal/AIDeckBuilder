import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import find_slide
from pptx import Presentation

from deck_machine.powerpoint_builder import build_deck


def test_a_full_outline_builds_a_checked_deck(workspace):
    result = build_deck("outline.json", "deck.pptx", workspace)
    assert (result.status, result.slide_count, result.problems) == ("success", 22, [])
    assert len(Presentation(workspace / result.file_path).slides) == 22
    copy = (workspace / result.file_path).with_name("outline.json")
    assert copy.read_text(encoding="utf-8") == (workspace / "outline.json").read_text(encoding="utf-8")


def test_an_earlier_build_is_never_overwritten(workspace):
    first = build_deck("outline.json", "deck.pptx", workspace)
    content = (workspace / first.file_path).read_bytes()
    second = build_deck("outline.json", "deck.pptx", workspace)
    assert first.file_path != second.file_path
    assert (workspace / first.file_path).read_bytes() == content


def test_an_incomplete_outline_fails_with_its_problems_and_writes_nothing(workspace, full_outline):
    full_outline["slides"] = [s for s in full_outline["slides"] if s.get("level") != 2]
    (workspace / "outline.json").write_text(json.dumps(full_outline), encoding="utf-8")
    result = build_deck("outline.json", "deck.pptx", workspace)
    assert result.status == "failed" and result.file_path is None
    assert any("Level 2" in problem for problem in result.problems)
    assert not (workspace / "output").exists()


def test_bad_inputs_fail_without_a_traceback(workspace):
    (workspace / "broken.json").write_text("{", encoding="utf-8")
    for outline, name in [
        ("broken.json", "deck.pptx"),
        ("missing.json", "deck.pptx"),
        ("../outline.json", "deck.pptx"),
        ("outline.json", "../deck.pptx"),
    ]:
        result = build_deck(outline, name, workspace)
        assert result.status == "failed" and result.problems, (outline, name)


def test_a_field_error_names_the_slide(workspace, full_outline):
    del find_slide(full_outline, "goals")["title"]
    (workspace / "outline.json").write_text(json.dumps(full_outline), encoding="utf-8")
    assert build_deck("outline.json", "deck.pptx", workspace).problems == [
        "Slide 2 ('goals'): missing field 'title' (required on an explanation slide): write a short title"
    ]


@pytest.mark.parametrize("outline_path", ["missing.json", "folder", "hebrew_encoding.json", "x" * 400])
def test_an_unreadable_outline_gives_a_plain_message(workspace, outline_path):
    (workspace / "folder").mkdir()
    (workspace / "hebrew_encoding.json").write_bytes("{שלום".encode("cp1255"))
    [problem] = build_deck(outline_path, "deck.pptx", workspace).problems
    assert "Errno" not in problem and "codec" not in problem
    assert str(workspace) not in problem


def test_extremely_nested_json_fails_without_a_traceback(workspace):
    (workspace / "outline.json").write_text("[" * 200_000, encoding="utf-8")
    assert build_deck("outline.json", "deck.pptx", workspace).status == "failed"


def test_a_broken_source_list_gives_plain_messages(workspace):
    (workspace / "sources.json").write_text('[{"id": "lab1"}]', encoding="utf-8")
    problems = "\n".join(build_deck("outline.json", "deck.pptx", workspace).problems)
    assert "lab1" in problems and "pydantic" not in problems


def test_a_repeated_source_id_is_rejected(workspace):
    entries = json.loads((workspace / "sources.json").read_text(encoding="utf-8"))
    (workspace / "sources.json").write_text(json.dumps([*entries, entries[0]]), encoding="utf-8")
    assert build_deck("outline.json", "deck.pptx", workspace).status == "failed"


@pytest.mark.skipif(sys.platform != "win32", reason="junctions exist only on Windows")
def test_a_junction_cannot_lead_out_of_the_workspace(workspace, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "outline.json").write_bytes((workspace / "outline.json").read_bytes())
    for name in ("link", "output"):
        subprocess.run(["cmd", "/c", "mklink", "/J", str(workspace / name), str(outside)], check=True, capture_output=True)
    assert "outside the workspace" in build_deck("link/outline.json", "deck.pptx", workspace).problems[0]
    assert "outside the workspace" in build_deck("outline.json", "deck.pptx", workspace).problems[0]
    assert [path.name for path in outside.iterdir()] == ["outline.json"]


def test_every_text_of_the_outline_reaches_its_slide(workspace, full_outline):
    """Does not use slide_texts.py, because the builder and the file check both rely on it."""
    result = build_deck("outline.json", "deck.pptx", workspace)
    for slide, content in zip(Presentation(workspace / result.file_path).slides, full_outline["slides"]):
        texts = [shape.text_frame.text for shape in slide.shapes if shape.has_text_frame]
        texts += [cell.text_frame.text for shape in slide.shapes if shape.has_table for cell in shape.table.iter_cells()]
        expected = [content["title"]]
        for field in ("points", "api_names", "boxes", "table_header"):
            expected += content.get(field) or []
        for field in ("limitation", "use_case", "code", "code_input", "expected_result"):
            expected += [content[field]] if content.get(field) else []
        expected += [cell for row in content.get("table_rows") or [] for cell in row]
        assert [text for text in expected if text not in "\n".join(texts)] == [], content["id"]


def save_changed_slide(workspace, full_outline, slide_id, field, value):
    find_slide(full_outline, slide_id)[field] = value
    (workspace / "outline.json").write_text(json.dumps(full_outline), encoding="utf-8")


@pytest.mark.parametrize("result_text", ["ערך {{x}}", "סוג placeholder"])
def test_the_file_check_agrees_with_the_outline_check(workspace, full_outline, result_text):
    """An accepted outline must not fail later for a rule that the outline check did not apply."""
    save_changed_slide(workspace, full_outline, "level1_code", "expected_result", result_text)
    result = build_deck("outline.json", "deck.pptx", workspace)
    assert result.status == "success" or result.file_path is None


def test_a_broken_character_in_code_names_the_slide(workspace, full_outline):
    save_changed_slide(workspace, full_outline, "level1_code", "code", "x = '\ud800'")
    problems = build_deck("outline.json", "deck.pptx", workspace).problems
    assert problems and all("Slide 6 ('level1_code')" in problem for problem in problems)
