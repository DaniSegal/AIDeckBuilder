"""Replays a real run: fixes by edit_file that added stray braces must not break the outline."""

import json

from conftest import find_slide
from scripted_model import ScriptedModel, build, call, read_skill, say, write_outline
from test_lines_form import write_lines_form

from deck_machine import settings
from deck_machine.fix_loop import create_deck

NOTES_PROBLEM = "קצר מדי"


def edit(old: str, new: str):
    return call("edit_file", file_path=settings.AGENT_OUTLINE_PATH, old_string=old, new_string=new)


def write(content: str):
    return call("write_file", file_path=settings.AGENT_OUTLINE_PATH, content=content)


def make_outline_with_a_problem(full_outline) -> tuple[dict, str]:
    """The notes of one slide are too short. Returns the outline and the notes that fix it."""
    good_notes = find_slide(full_outline, "goals")["speaker_notes"]
    find_slide(full_outline, "goals")["speaker_notes"] = NOTES_PROBLEM
    return json.loads(write_lines_form(full_outline)), good_notes


def list_answers(model: ScriptedModel, tool_name: str) -> list:
    return [m for m in model.received[-1] if getattr(m, "name", None) == tool_name]


def read_log(outcome) -> list[dict]:
    lines = (outcome.folder / settings.LOG_FILE_NAME).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_an_edit_that_would_break_the_json_is_undone_and_the_build_is_reached(agent_workspace, full_outline):
    outline, good_notes = make_outline_with_a_problem(full_outline)
    code_line = '"print(find_lab.invoke({\\"course\\": course}))"'
    model = ScriptedModel(replies=[
        read_skill(), write_outline(outline), build(), say("failed"),
        edit(code_line, code_line + "}}"),
        edit(NOTES_PROBLEM, good_notes), build(), say("done"),
    ])
    outcome = create_deck(model, agent_workspace)
    refused, accepted = list_answers(model, "edit_file")
    assert refused.status == "error" and "nothing was changed" in refused.text
    assert "line " in refused.text and "column " in refused.text and accepted.status == "success"
    assert outcome.status == "success", outcome.problems
    text = (agent_workspace / "outline.json").read_text(encoding="utf-8")
    assert "}}," not in text.split(code_line)[1][:5] and json.loads(text)
    [undone] = [line for line in read_log(outcome) if line["event"] == "edit_undone"]
    assert "line " in undone["reason"] and "find_lab" not in undone["reason"]


def test_a_broken_new_outline_is_kept_said_at_once_and_can_be_replaced(agent_workspace, full_outline):
    model = ScriptedModel(replies=[
        read_skill(), write('{"slides": [}'), write(write_lines_form(full_outline)), build(), say("done"),
    ])
    outcome = create_deck(model, agent_workspace)
    broken, repaired = list_answers(model, "write_file")
    assert broken.status == "success" and "not valid JSON: line 1" in broken.text
    assert repaired.status == "success" and "valid JSON now" in repaired.text
    assert outcome.status == "success", outcome.problems


def test_a_fix_round_may_replace_the_outline_and_earlier_copies_stay(agent_workspace, full_outline):
    fixed = write_lines_form(json.loads(json.dumps(full_outline)))
    outline, _ = make_outline_with_a_problem(full_outline)
    model = ScriptedModel(replies=[
        read_skill(), write_outline(outline), write(fixed), build(), say("failed"),
        write("{broken"), write(fixed), build(), say("done"),
    ])
    outcome = create_deck(model, agent_workspace)
    first, second, third, fourth = list_answers(model, "write_file")
    assert (first.status, second.status) == ("success", "error")
    assert third.status == "error" and "nothing was changed" in third.text
    assert fourth.status == "success" and outcome.status == "success", outcome.problems
    round_1 = (outcome.folder / "round_1" / "outline.json").read_text(encoding="utf-8")
    assert NOTES_PROBLEM in round_1
    assert NOTES_PROBLEM not in (agent_workspace / "outline.json").read_text(encoding="utf-8")


def test_a_round_without_a_build_keeps_only_the_last_check_and_the_current_reason(agent_workspace, full_outline):
    outline, _ = make_outline_with_a_problem(full_outline)
    model = ScriptedModel(replies=[
        read_skill(), write_outline(outline), build(), build(), say("failed"),
        say("I give up"), say("I give up"),
    ])
    outcome = create_deck(model, agent_workspace)
    assert not any("refused" in problem for problem in outcome.problems), outcome.problems
    assert outcome.problems[0] == "build_deck was not run in this round"
    assert any("speaker notes have 2 words" in problem for problem in outcome.problems)
