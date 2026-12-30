import pytest
from conftest import SKILL_FILE
from langchain_core.messages import ToolMessage

from deck_machine.agent_recorder import AgentRecorder
from deck_machine.run_log import RunLog
from deck_machine.skill_proof import SkillReading


@pytest.mark.parametrize(("content", "logged"), [('{"slides": []}', 1), ('{"slides": [', 0)])
def test_a_write_is_logged_as_an_outline_only_when_it_is_readable_json(workspace, tmp_path, content, logged):
    log_file = tmp_path / "log.jsonl"
    recorder = AgentRecorder(RunLog(log_file), SkillReading(SKILL_FILE), workspace)
    (workspace / "outline.json").write_text(content, encoding="utf-8")
    result = ToolMessage(content="done", name="write_file", tool_call_id="1")
    recorder._record_tool_call({"name": "write_file", "args": {"file_path": "/outline.json"}}, result)
    assert log_file.read_text(encoding="utf-8").count('"outline_written"') == logged


def test_a_path_that_leads_nowhere_is_not_copied_into_the_log(workspace, tmp_path):
    recorder = AgentRecorder(RunLog(tmp_path / "log.jsonl"), SkillReading(SKILL_FILE), workspace)
    for path in ("C:\\Users\\somebody\\x", "/Users/somebody/x", "\\\\server\\somebody", "../somebody"):
        assert "somebody" not in recorder._describe_target({"file_path": path}), path
    assert recorder._describe_target({"spec_path": "/outline.json"}) == "outline.json"
    assert recorder._describe_target({}) is None
