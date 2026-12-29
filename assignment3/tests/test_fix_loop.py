"""Whole runs through the real create_deep_agent, with a scripted model."""

import copy
import json
import re

from conftest import find_slide
from langchain_core.messages import AIMessage
from pptx import Presentation
from scripted_model import ScriptedModel, build, call, read_skill, say, write_outline

from deck_machine import settings
from deck_machine.fix_loop import create_deck

GOOD_TITLE = "מטרות למידה"
LONG_TITLE = "כותרת ארוכה מאוד " * 5


def run(workspace, *replies):
    model = ScriptedModel(replies=list(replies))
    return model, create_deck(model, workspace)


def make_bad_outline(full_outline: dict) -> dict:
    outline = copy.deepcopy(full_outline)
    find_slide(outline, "goals")["title"] = LONG_TITLE
    return outline


def fix_the_title():
    return call("edit_file", file_path="/outline.json", old_string=LONG_TITLE, new_string=GOOD_TITLE)


def read_json(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_log(outcome) -> list[dict]:
    lines = (outcome.folder / "log.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def list_tool_errors(model) -> list[str]:
    return [m.content for m in model.received[-1] if m.type == "tool" and m.status == "error"]


def test_success_the_first_time(agent_workspace, full_outline):
    model, outcome = run(agent_workspace, read_skill(), write_outline(full_outline), build(), say("Done."))
    assert (outcome.status, outcome.problems, outcome.stop_reason) == ("success", [], None)
    assert len(Presentation(agent_workspace / outcome.deck_path).slides) == 22
    assert outcome.deck_path.startswith(f"output/{outcome.folder.name}/round_1/")
    report = read_json(outcome.folder / "final_report.json")
    assert (report["status"], report["rounds"], report["model_calls"], report["evaluator_calls"]) == (
        "success", 1, 4, 0
    )
    assert report["skill_proof"]["skill_read_whole"] and not report["skill_proof"]["followed"]
    assert report["library_versions"]["deepagents"] == "0.6.8"
    assert (outcome.folder / "round_1" / "outline.json").is_file()
    assert read_json(outcome.folder / "round_1" / "report.json")["failed_checks"] == []


def test_the_report_adds_up_the_tokens_the_model_states(agent_workspace):
    usage = {"input_tokens": 10, "output_tokens": 3, "total_tokens": 13}
    reply = say("No.").model_copy(update={"usage_metadata": usage})
    model, outcome = run(agent_workspace, reply, reply.model_copy(), say("No."))
    assert read_json(outcome.folder / "final_report.json")["tokens"] == {
        "input_tokens": 20, "output_tokens": 6, "total_tokens": 26
    }


def test_the_problems_are_sent_back_and_fixed(agent_workspace, full_outline):
    model, outcome = run(
        agent_workspace,
        read_skill(), write_outline(make_bad_outline(full_outline)), build(), say("It failed."),
        fix_the_title(), build(), say("Done."),
    )
    assert outcome.status == "success"
    fix_message = model.received[4][-1]
    assert fix_message.type == "human" and "Slide 2 ('goals'): title is too long" in fix_message.content
    first = read_json(outcome.folder / "round_1" / "report.json")
    second = read_json(outcome.folder / "round_2" / "report.json")
    assert first["status"] == "failed" and first["deck"] is None
    assert (outcome.folder / "round_1" / "outline.json").is_file()
    assert second["changes_since_previous_outline"]["changed"] == {"goals": ["title"]}
    assert second["recheck"]["fixed"] == first["failed_checks"] and second["recheck"]["still_failing"] == []


def test_two_fix_rounds_at_most(agent_workspace, full_outline):
    model, outcome = run(
        agent_workspace,
        read_skill(), write_outline(make_bad_outline(full_outline)), build(), say("It failed."),
        build(), say("Same."), build(), say("Same."),
        fix_the_title(), build(), say("Never reached."),
    )
    assert outcome.status == "failed" and outcome.deck_path is None
    assert any("title is too long" in problem for problem in outcome.problems)
    report = read_json(outcome.folder / "final_report.json")
    assert (report["rounds"], report["model_calls"]) == (3, 8) and report["remaining_problems"]
    assert len(model.replies) == 3
    assert [line["event"] for line in read_log(outcome)].count("fix_requested") == 2


def test_the_call_limit_covers_all_rounds_together(agent_workspace, full_outline, monkeypatch):
    monkeypatch.setattr(settings, "MAXIMUM_MODEL_CALLS", 6)
    model, outcome = run(
        agent_workspace,
        read_skill(), write_outline(make_bad_outline(full_outline)), build(), say("It failed."),
        *[call("ls", path="/") for _ in range(10)],
    )
    assert outcome.status == "failed" and "6 model calls" in outcome.stop_reason
    assert len(model.received) == 6
    assert read_json(outcome.folder / "final_report.json")["rounds"] == 2
    assert "limit_reached" in [line["event"] for line in read_log(outcome)]


def test_build_is_refused_until_the_skill_was_read(agent_workspace, full_outline):
    model, outcome = run(agent_workspace, write_outline(full_outline), build(), say("Stopping."))
    assert outcome.status == "failed"
    assert outcome.problems[0] == "build_deck was not run in this round"
    assert "SKILL.md was not read to its end" in outcome.problems
    assert "Read the whole SKILL.md first" in model.received[2][-1].content
    assert not list((agent_workspace / "output").rglob("*.pptx"))


def test_reading_part_of_the_skill_is_not_enough(agent_workspace, full_outline):
    model, outcome = run(
        agent_workspace,
        read_skill(limit=20), write_outline(full_outline), build(),
        read_skill(offset=20), build(), say("Done."),
    )
    assert outcome.status == "success"
    reads = [line["whole_file"] for line in read_log(outcome) if line["event"] == "skill_read"]
    assert reads == [False, True]


def test_a_second_build_in_one_round_is_refused(agent_workspace, full_outline):
    model, outcome = run(
        agent_workspace, read_skill(), write_outline(full_outline), build(), build(), say("Done."),
    )
    assert outcome.status == "success"
    assert "already called in this round" in model.received[4][-1].content
    assert len(list((agent_workspace / "output").rglob("*.pptx"))) == 1


def test_an_agent_that_never_builds_fails_every_round(agent_workspace):
    model, outcome = run(agent_workspace, say("No."), say("No."), say("No."))
    assert outcome.status == "failed" and len(model.received) == 3
    assert read_json(outcome.folder / "round_3" / "report.json")["build_deck_ran"] is False


def test_an_api_failure_gives_a_clean_report(agent_workspace):
    secret = RuntimeError("Incorrect API key sk-proj-SECRET123 in C:\\Users\\somebody\\file")
    model, outcome = run(agent_workspace, secret)
    assert outcome.status == "failed" and outcome.stop_reason == "the model or its API failed (RuntimeError)"
    for file in outcome.folder.rglob("*"):
        if file.is_file():
            text = file.read_text(encoding="utf-8")
            assert not re.search("SECRET123|somebody|Traceback", text), file.name


def test_an_outline_of_an_earlier_run_is_moved_away(agent_workspace, full_outline):
    (agent_workspace / "outline.json").write_text(json.dumps(full_outline), encoding="utf-8")
    model, outcome = run(agent_workspace, read_skill(), build(), say("Done."))
    assert outcome.status == "failed"
    assert (outcome.folder / "previous_outline.json").is_file()
    assert not (agent_workspace / "outline.json").exists()


def test_the_report_says_when_the_skill_rule_was_followed(agent_workspace, full_outline):
    outline = copy.deepcopy(full_outline)
    for level in settings.LEVEL_NAMES:
        last = [s for s in outline["slides"] if s.get("level") == level and s["type"] != "title"][-1]
        last["title"] = f"מתי בוחרים ברמה {level}"
    model, outcome = run(agent_workspace, read_skill(), write_outline(outline), build(), say("Done."))
    assert outcome.status == "success"
    assert read_json(outcome.folder / "final_report.json")["skill_proof"]["followed"]


def test_the_log_shows_each_step_without_contents(agent_workspace, full_outline):
    model, outcome = run(agent_workspace, read_skill(), write_outline(full_outline), build(), say("Done."))
    log = read_log(outcome)
    events = [line["event"] for line in log]
    steps = ["skill_read", "outline_written", "build_deck_called", "check_result"]
    assert [events.index(step) for step in steps] == sorted(events.index(step) for step in steps)
    skill_read = log[events.index("skill_read")]
    assert skill_read["whole_file"] and len(skill_read["sha256"]) == 64
    text = (outcome.folder / "log.jsonl").read_text(encoding="utf-8")
    assert str(agent_workspace) not in text and "Users" not in text
    assert "speaker_notes" not in text and full_outline["slides"][1]["title"] not in text


def ask_together(*messages) -> AIMessage:
    """One model message with several tool calls. The agent runs them at the same time."""
    return AIMessage(content="", tool_calls=[tool_call for message in messages for tool_call in message.tool_calls])


def test_edits_sent_together_are_all_kept(agent_workspace, full_outline):
    outline = copy.deepcopy(full_outline)
    slides = outline["slides"][:10]
    for number, slide in enumerate(slides):
        slide["title"] = f"OLD_{number}_{'x' * 45}"
    edits = [
        call("edit_file", file_path="/outline.json", old_string=slide["title"], new_string=f"NEW_{number}_")
        for number, slide in enumerate(slides)
    ]
    model, outcome = run(
        agent_workspace, read_skill(), write_outline(outline), build(), say("It failed."),
        ask_together(*edits), say("Stopping."), say("Stopping."),
    )
    answers = [m for m in model.received[-1] if m.type == "tool" and m.name == "edit_file"]
    text = (agent_workspace / "outline.json").read_text(encoding="utf-8")
    json.loads(text)
    lost = [n for n, answer in enumerate(answers) if answer.status == "success" and f"NEW_{n}_" not in text]
    assert lost == [], "edits that were reported as done are not in the file"


def test_two_builds_sent_together_run_once(agent_workspace, full_outline):
    model, outcome = run(
        agent_workspace, read_skill(), write_outline(full_outline), ask_together(build(), build()), say("Done."),
    )
    builds = [line for line in read_log(outcome) if line["event"] == "build_deck_called"]
    assert [line.get("status") for line in builds].count(None) == 1


def test_the_skill_proof_is_about_the_outline_that_was_built(agent_workspace, full_outline):
    edits = []
    for level in settings.LEVEL_NAMES:
        last = [s for s in full_outline["slides"] if s.get("level") == level and s["type"] != "title"][-1]
        edits.append(call(
            "edit_file", file_path="/outline.json",
            old_string=f'"title": "{last["title"]}"', new_string=f'"title": "מתי בוחרים {level}"',
        ))
    model, outcome = run(agent_workspace, read_skill(), write_outline(full_outline), build(), *edits, say("Done."))
    assert outcome.status == "success" and list_tool_errors(model) == []
    assert "מתי בוחרים" not in (outcome.folder / "round_1" / "outline.json").read_text(encoding="utf-8")
    assert not read_json(outcome.folder / "final_report.json")["skill_proof"]["followed"]


def test_a_build_sent_with_other_calls_is_refused_and_stays_unused(agent_workspace, full_outline):
    model, outcome = run(
        agent_workspace,
        read_skill(), write_outline(full_outline), ask_together(build(), call("ls", path="/")), build(), say("Done."),
    )
    assert outcome.status == "success"
    assert "must be alone in its message" in list_tool_errors(model)[0]


def test_an_outline_that_is_not_json_does_not_use_up_the_build(agent_workspace, full_outline):
    broken = call("write_file", file_path="/outline.json", content='{"slides": [\n {"id": "a",, }\n]}')
    model, outcome = run(agent_workspace, read_skill(), broken, build(), say("Stopping."), say("No."), say("No."))
    refusal = model.received[3][-1].content
    assert "line 2, column" in refusal and "near" in refusal
    refused = [line for line in read_log(outcome) if line.get("status") == "refused"]
    assert refused[0]["reason"] == "outline is not JSON"
    assert any("not valid JSON" in problem for problem in outcome.problems)
    assert (outcome.folder / "round_1" / "outline.json").is_file()


def test_a_write_after_the_build_changes_nothing(agent_workspace, full_outline):
    model, outcome = run(
        agent_workspace,
        read_skill(), write_outline(full_outline), build(),
        call("edit_file", file_path="/outline.json", old_string='"slides"', new_string='"other"'), say("Done."),
    )
    assert "already built" in model.received[4][-1].content
    assert '"slides"' in (agent_workspace / "outline.json").read_text(encoding="utf-8")
    assert [line["event"] for line in read_log(outcome)].count("outline_written") == 1


def test_a_successful_deck_without_the_proof_rule_gets_a_warning(agent_workspace, full_outline):
    model, outcome = run(agent_workspace, read_skill(), write_outline(full_outline), build(), say("Done."))
    assert outcome.status == "success" and "proof rule" in outcome.warnings[0]
    assert read_json(outcome.folder / "final_report.json")["warnings"] == outcome.warnings


def test_a_failure_of_the_program_is_not_blamed_on_the_model(agent_workspace, full_outline, monkeypatch):
    def fail(*arguments, **options):
        raise KeyError("secret text")

    monkeypatch.setattr("deck_machine.build_gate.build_deck", fail)
    model, outcome = run(agent_workspace, read_skill(), write_outline(full_outline), build())
    assert outcome.stop_reason.startswith("the program itself failed (KeyError in build_gate.py line ")
    assert "secret" not in (outcome.folder / "log.jsonl").read_text(encoding="utf-8")


def test_a_build_with_company_is_shown_to_the_next_round(agent_workspace, full_outline):
    together = ask_together(build(), call("ls", path="/"))
    model, outcome = run(
        agent_workspace, read_skill(), write_outline(full_outline), together, say("Stopping."),
        build(), say("Done."),
    )
    assert outcome.status == "success"
    fix_message = model.received[4][-1].content
    assert "must be alone in its message" in fix_message and "Several edits may share a message" in fix_message
    first = read_json(outcome.folder / "round_1" / "report.json")
    assert any("must be alone" in problem for problem in first["failed_checks"])
    reasons = [line["reason"] for line in read_log(outcome) if line.get("status") == "refused"]
    assert reasons == ["not alone in its message"]


def test_a_missing_outline_does_not_use_up_the_build(agent_workspace, full_outline):
    model, outcome = run(agent_workspace, read_skill(), build(), write_outline(full_outline), build(), say("Done."))
    assert outcome.status == "success"
    assert "was not found" in model.received[2][-1].content


def test_a_round_ends_after_too_many_refused_builds(agent_workspace):
    model, outcome = run(agent_workspace, read_skill(), *[build() for _ in range(20)])
    assert outcome.status == "failed" and outcome.stop_reason is None
    assert len(model.received) == 1 + 3 * settings.MAXIMUM_REFUSED_BUILDS
    report = read_json(outcome.folder / "round_1" / "report.json")
    assert "5 refused build_deck calls" in report["round_stop_reason"]
    assert any("5 refused" in problem for problem in outcome.problems)
    assert [line["event"] for line in read_log(outcome)].count("round_stopped") == 3
