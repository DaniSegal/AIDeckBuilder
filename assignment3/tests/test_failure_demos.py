import json
from dataclasses import replace

import pytest

import show_failures
from deck_machine import powerpoint_builder, settings
from deck_machine.failure_demos import Demo, run_failure_demos, show_shape_outside_slide
from deck_machine.failure_report import format_failure_report, write_failure_report
from deck_machine.privacy_scan import find_private_kinds

CAUGHT = Demo("missing level", "A level was removed", "Level 3", ["Level 3 is missing"], "Refused.", [], [])


@pytest.fixture
def outline_file(tmp_path, full_outline):
    file_path = tmp_path / "outline.json"
    file_path.write_text(json.dumps(full_outline, ensure_ascii=False), encoding="utf-8")
    return file_path


def test_every_failure_is_caught_and_passes_after_repair(outline_file, tmp_path):
    demos = run_failure_demos(outline_file)
    assert [demo.name for demo in demos if not demo.passed] == [], demos
    assert len(demos) == 5
    write_failure_report(tmp_path / "report", demos, tmp_path)
    text = (tmp_path / "report/report.md").read_text(encoding="utf-8")
    assert find_private_kinds(text) == []
    assert "Temp" not in text and "is not here" in text
    data = json.loads((tmp_path / "report/report.json").read_text(encoding="utf-8"))
    assert all(demo["passed"] for demo in data["demos"])


def test_the_layout_demo_fails_when_build_deck_ignores_the_check(monkeypatch, outline_file):
    check = powerpoint_builder.check_deck_file
    monkeypatch.setattr(powerpoint_builder, "check_deck_file", lambda *arguments: (check(*arguments)[0], []))
    demo = show_shape_outside_slide(outline_file.read_text(encoding="utf-8"), settings.WORKSPACE_FOLDER)
    assert not demo.is_caught and demo.reported == []


@pytest.mark.parametrize("change", [
    {"reported": []},
    {"reported": ["another problem"]},
    {"stray_files": ["deck.pptx"]},
    {"problems_after_repair": ["still broken"]},
])
def test_a_failure_that_is_not_caught_or_not_repaired_does_not_pass(change):
    assert CAUGHT.passed
    assert not replace(CAUGHT, **change).passed


def test_the_report_says_when_a_failure_was_not_caught():
    text = format_failure_report([replace(CAUGHT, reported=[])], None)
    assert "Missing level: NOT CAUGHT" in text and "- nothing" in text


def test_the_command_exits_with_1_when_a_failure_is_not_caught(monkeypatch, tmp_path, outline_file):
    folder = tmp_path / "workspace"
    folder.mkdir()
    outline_file.rename(folder / settings.DEFAULT_OUTLINE_FILE_NAME)
    monkeypatch.setattr(settings, "WORKSPACE_FOLDER", folder)
    monkeypatch.setattr(show_failures, "run_failure_demos", lambda file_path: [replace(CAUGHT, reported=[])])
    assert show_failures.main() == 1
    assert (tmp_path / settings.FAILURE_DEMOS_FOLDER / "report.md").is_file()
