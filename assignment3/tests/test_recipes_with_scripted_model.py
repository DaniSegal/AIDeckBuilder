"""The model recipes of the Skill, run through the real libraries with a scripted model."""

import deepagents
import langchain_openai
from langchain.tools import tool
from scripted_model import ScriptedModel, call, say
from test_code_recipe import LEVEL_1_WITH_MODEL, LEVEL_4


@tool
def find_lab(lab_id: str) -> str:
    """Return the topic of a course lab."""
    return "LangGraph"


def test_the_level_1_recipe_prints_the_tool_call_of_the_model(monkeypatch, capsys):
    model = ScriptedModel(replies=[call("find_lab", lab_id="lab2")])
    monkeypatch.setattr(langchain_openai, "ChatOpenAI", lambda **options: model)
    exec(LEVEL_1_WITH_MODEL, {"find_lab": find_lab, "question": "What is lab2 about?"})
    assert capsys.readouterr().out == "find_lab {'lab_id': 'lab2'}\n"


def test_the_level_4_recipe_shows_the_file_the_agent_wrote(monkeypatch, capsys, tmp_path):
    model = ScriptedModel(replies=[
        call("write_file", file_path="study_guide.md", content="# Labs\n- lab2: LangGraph"),
        say("Done."),
    ])
    create = deepagents.create_deep_agent
    monkeypatch.setattr(
        deepagents, "create_deep_agent", lambda **options: create(**options | {"model": model})
    )
    monkeypatch.chdir(tmp_path)
    exec(LEVEL_4, {"find_lab": find_lab, "task": "Write study_guide.md"})
    assert capsys.readouterr().out == "/study_guide.md\n# Labs\n- lab2: LangGraph\n"
    # The default backend keeps the file in the result only.
    assert list(tmp_path.iterdir()) == []
