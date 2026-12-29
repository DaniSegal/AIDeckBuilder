import json

from deck_machine.run_log import RunLog


def test_each_event_is_one_json_line_without_empty_fields(tmp_path):
    log = RunLog(tmp_path / "log.jsonl")
    log.record("run_started")
    log.round = 2
    log.record("tool_call", tool="ls", target=".", size=0)
    first, second = map(json.loads, log.file_path.read_text(encoding="utf-8").splitlines())
    assert set(first) == {"time", "round", "event"}
    assert (second["round"], second["tool"], second["size"]) == (2, "ls", 0)
