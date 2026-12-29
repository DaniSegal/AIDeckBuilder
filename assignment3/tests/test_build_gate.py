import pytest
from conftest import SKILL_FILE

from deck_machine.build_gate import BuildGate
from deck_machine.run_log import RunLog
from deck_machine.skill_proof import SkillReading


@pytest.fixture
def gate(workspace, tmp_path) -> BuildGate:
    reading = SkillReading(SKILL_FILE)
    reading.note_shown_text("".join(f"{number}\ttext\n" for number in range(1, reading.line_count + 1)))
    gate = BuildGate(workspace, reading, RunLog(tmp_path / "log.jsonl"))
    folder = workspace / "output" / "round_1"
    folder.mkdir(parents=True)
    gate.start_round(folder)
    return gate


@pytest.mark.parametrize("spec_path", [
    "/../x", "/../outline.json", "..\\outline.json", "C:\\x", "/C:/x", "\\\\server\\x", "//server/x",
    "/output/outline.json", "/sources.json", "", "/",
])
def test_only_the_workspace_outline_can_be_built(gate, spec_path):
    answer = gate.build(spec_path, "deck.pptx")
    assert answer["status"] == "refused" and gate.result is None
    assert str(gate.workspace) not in answer["problems"][0]


@pytest.mark.parametrize("spec_path", ["/outline.json", "outline.json"])
def test_the_outline_is_built_once(gate, spec_path):
    answer = gate.build(spec_path, "deck.pptx")
    assert (answer["status"], answer["slide_count"], answer["problems"]) == ("success", 22, [])
    assert answer["path"] == "output/round_1/deck.pptx"
    assert gate.build(spec_path, "deck.pptx")["status"] == "refused"


def test_a_bad_deck_name_is_refused_and_leaves_the_build_unused(gate):
    answer = gate.build("/outline.json", "../deck.pptx")
    assert answer["status"] == "refused" and answer["path"] is None
    assert gate.build("/outline.json", "deck.pptx")["status"] != "refused"
