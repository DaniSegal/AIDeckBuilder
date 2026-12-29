from conftest import SKILL_FILE

from deck_machine.agent_recorder import AgentRecorder
from deck_machine.run_log import RunLog
from deck_machine.skill_proof import SkillReading


def test_a_path_that_leads_nowhere_is_not_copied_into_the_log(workspace, tmp_path):
    recorder = AgentRecorder(RunLog(tmp_path / "log.jsonl"), SkillReading(SKILL_FILE), workspace)
    for path in ("C:\\Users\\somebody\\x", "/Users/somebody/x", "\\\\server\\somebody", "../somebody"):
        assert "somebody" not in recorder._describe_target({"file_path": path}), path
    assert recorder._describe_target({"spec_path": "/outline.json"}) == "outline.json"
    assert recorder._describe_target({}) is None
