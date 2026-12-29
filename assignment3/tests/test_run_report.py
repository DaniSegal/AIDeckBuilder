import json
from types import SimpleNamespace

from deck_machine.run_report import RunReport


def save(report, folder, number, problems):
    folder.mkdir()
    result = SimpleNamespace(status="failed", file_path=None, slide_count=0, problems=problems)
    report.save_round(number, folder, result, True, None)
    return json.loads((folder / "report.json").read_text(encoding="utf-8"))


def test_a_round_report_says_what_changed_and_what_was_fixed(tmp_path):
    report = RunReport(tmp_path, tmp_path, SimpleNamespace(model_name="test-model"))
    outline = tmp_path / "outline.json"
    outline.write_text('{"slides": [{"id": "a", "title": "1"}, {"id": "b"}]}', encoding="utf-8")
    save(report, tmp_path / "round_1", 1, ["first", "second"])
    outline.write_text('{"slides": [{"id": "a", "title": "2"}, {"id": "c"}]}', encoding="utf-8")
    second = save(report, tmp_path / "round_2", 2, ["second", "third"])
    assert second["changes_since_previous_outline"] == {
        "added": ["c"], "removed": ["b"], "changed": {"a": ["title"]}
    }
    assert second["recheck"] == {"fixed": ["first"], "still_failing": ["second"], "new": ["third"]}


def test_a_broken_outline_is_still_kept_and_reported(tmp_path):
    report = RunReport(tmp_path, tmp_path, SimpleNamespace(model_name="test-model"))
    (tmp_path / "outline.json").write_text("{", encoding="utf-8")
    first = save(report, tmp_path / "round_1", 1, ["not valid JSON"])
    assert "no earlier readable outline" in first["changes_since_previous_outline"]
    assert (tmp_path / "round_1" / "outline.json").read_text(encoding="utf-8") == "{"
