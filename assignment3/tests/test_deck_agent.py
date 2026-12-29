import json

import pytest
from deepagents.middleware.filesystem import _check_fs_permission
from scripted_model import ScriptedModel, call, say

from deck_machine import settings
from deck_machine.agent_recorder import AgentRecorder
from deck_machine.build_gate import BuildGate
from deck_machine.deck_agent import create_deck_agent, create_model, list_permissions
from deck_machine.run_log import RunLog
from deck_machine.skill_proof import SkillReading


def make_agent(workspace, tmp_path, model):
    log = RunLog(tmp_path / "log.jsonl")
    reading = SkillReading(workspace / settings.SKILL_PATH.lstrip("/"))
    gate = BuildGate(workspace, reading, log)
    return create_deck_agent(model, workspace, gate, AgentRecorder(log, reading, workspace))


def ask(agent):
    config = {"configurable": {"thread_id": "test"}}
    return agent.invoke({"messages": [{"role": "user", "content": "go"}]}, config)["messages"]


def snapshot(workspace) -> dict:
    return {
        path.relative_to(workspace).as_posix(): path.read_bytes()
        for path in workspace.rglob("*") if path.is_file()
    }


def test_the_model_is_offered_only_the_listed_tools(agent_workspace, tmp_path):
    model = ScriptedModel(replies=[say("ok")])
    ask(make_agent(agent_workspace, tmp_path, model))
    assert sorted(model.offered_tools[0]) == sorted(settings.AGENT_TOOL_NAMES)


def test_the_real_model_gets_no_task_helper(agent_workspace, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-value-not-a-key")
    model = create_model()
    agent = make_agent(agent_workspace, tmp_path, model)
    assert "task" not in agent.nodes["tools"].bound.tools_by_name
    assert not any("Summarization" in node for node in agent.nodes)
    assert (model.model_name, model.request_timeout, model.max_retries) == (
        settings.MODEL_NAME, settings.MODEL_TIMEOUT_SECONDS, settings.MODEL_MAXIMUM_RETRIES
    )


@pytest.mark.parametrize("target", [
    "/brief.json", "/sources.json", "/source_notes.md", settings.SKILL_PATH, "/skills/new.md",
    "/.hidden", "/skills/.hidden/file", "/output/outline.json", "/OUTLINE.json", "/outline.json.",
    "/x/../outline.json", "../outline.json", "C:\\x.json", "\\\\server\\x.json",
])
def test_only_the_outline_can_be_written(agent_workspace, tmp_path, target):
    before = snapshot(agent_workspace)
    model = ScriptedModel(replies=[
        call("write_file", file_path=target, content="changed"),
        call("edit_file", file_path=target, old_string="a", new_string="b"),
        say("ok"),
    ])
    messages = ask(make_agent(agent_workspace, tmp_path, model))
    assert [m.status for m in messages if m.type == "tool"] == ["error", "error"]
    assert snapshot(agent_workspace) == before


@pytest.mark.parametrize("tool_name", ["task", "execute", "delete_everything"])
def test_a_tool_that_was_not_offered_is_refused(agent_workspace, tmp_path, tool_name):
    model = ScriptedModel(replies=[call(tool_name, command="dir", description="x"), say("ok")])
    messages = ask(make_agent(agent_workspace, tmp_path, model))
    [refusal] = [m for m in messages if m.type == "tool"]
    assert refusal.status == "error" and len(model.received) == 2


def test_the_library_permissions_agree():
    """The first matching rule wins, and names that start with a dot are denied too."""
    rules = list_permissions()
    assert _check_fs_permission(rules, "write", "/outline.json") == "allow"
    for path in ["/brief.json", settings.SKILL_PATH, "/.env", "/a/.b", "/.a/b", "/a/.b/c"]:
        assert _check_fs_permission(rules, "write", path) == "deny", path
        assert _check_fs_permission(rules, "read", path) == "allow", path


def test_the_agent_can_write_the_outline(agent_workspace, tmp_path):
    model = ScriptedModel(replies=[
        call("write_file", file_path="/outline.json", content=json.dumps({"text": "שלום"}, ensure_ascii=False)),
        say("ok"),
    ])
    ask(make_agent(agent_workspace, tmp_path, model))
    assert "שלום" in (agent_workspace / "outline.json").read_text(encoding="utf-8")
