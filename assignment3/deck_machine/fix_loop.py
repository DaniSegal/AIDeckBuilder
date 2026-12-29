"""Asks the agent for a deck, sends the problems back at most twice, and decides the final status."""

import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain_core.language_models import BaseChatModel

from deck_machine import settings
from deck_machine.agent_recorder import AgentRecorder
from deck_machine.build_gate import BuildGate
from deck_machine.deck_agent import create_deck_agent
from deck_machine.powerpoint_builder import BuildResult
from deck_machine.run_errors import describe_model_error, describe_program_error
from deck_machine.run_log import RunLog
from deck_machine.run_report import RunReport
from deck_machine.safe_paths import resolve_inside_workspace
from deck_machine.tracing import switch_off_tracing
from deck_machine.skill_proof import SkillReading

FIRST_MESSAGE = f"Create the presentation that /{settings.BRIEF_FILE_NAME} orders."
NEVER_BUILT = "build_deck was not run in this round"


@dataclass
class RunOutcome:
    status: str
    folder: Path
    deck_path: str | None
    problems: list[str]
    stop_reason: str | None
    warnings: list[str] = field(default_factory=list)


def create_deck(model: BaseChatModel, workspace: Path = settings.WORKSPACE_FOLDER) -> RunOutcome:
    switch_off_tracing()
    folder = _start_run_folder(workspace)
    log = RunLog(folder / settings.LOG_FILE_NAME)
    skill_reading = SkillReading(workspace / settings.SKILL_PATH.lstrip("/"))
    gate = BuildGate(workspace, skill_reading, log)
    recorder = AgentRecorder(log, skill_reading, workspace)
    agent = create_deck_agent(model, workspace, gate, recorder)
    report = RunReport(folder, workspace, model)
    log.record("run_started")
    outcome = _run_rounds(agent, gate, recorder, log, report, folder)
    outcome.warnings = report.save_final(outcome.status, outcome.stop_reason, outcome.problems, recorder, agent)
    log.record("run_finished", status=outcome.status)
    return outcome


def _run_rounds(agent, gate: BuildGate, recorder: AgentRecorder, log: RunLog, report: RunReport, folder: Path) -> RunOutcome:
    config = {"configurable": {"thread_id": folder.name}}
    problems: list[str] = []
    checked_problems: list[str] = []
    for number in range(1, settings.MAXIMUM_FIX_ROUNDS + 2):
        log.round = number
        round_folder = folder / f"round_{number}"
        round_folder.mkdir()
        if number > 1:
            log.record("fix_requested", size=len(problems))
        gate.start_round(round_folder)
        message = FIRST_MESSAGE if number == 1 else _write_fix_message(problems)
        stop_reason = _ask_agent(agent, config, message, recorder, log)
        result = gate.result or BuildResult("failed", problems=_explain_no_build(gate, checked_problems))
        if gate.result:
            checked_problems = result.problems
        problems = result.problems
        report.save_round(
            number, round_folder, result, gate.result is not None, stop_reason,
            round_stop_reason=gate.round_stop_reason,
        )
        if result.status == "success" or stop_reason:
            break
    status = "success" if result.status == "success" else "failed"
    return RunOutcome(status, folder, result.file_path, problems, stop_reason)


def _ask_agent(agent, config: dict, message: str, recorder: AgentRecorder, log: RunLog) -> str | None:
    """Returns why the run cannot go on, or None."""
    try:
        agent.invoke({"messages": [{"role": "user", "content": message}]}, config)
    except ModelCallLimitExceededError:
        log.record("limit_reached", status="failed")
        return f"the limit of {settings.MAXIMUM_MODEL_CALLS} model calls was reached"
    except Exception as error:  # any API, library or program failure ends the run with a report
        return _record_failure(error, error is recorder.model_error, log)
    return None


def _record_failure(error: Exception, came_from_model: bool, log: RunLog) -> str:
    if came_from_model:
        kind = describe_model_error(error)
        log.record("model_error", status=kind)
        return f"the model or its API failed ({kind})"
    place = describe_program_error(error)
    log.record("program_error", status=place)
    return f"the program itself failed ({place})"


def _write_fix_message(problems: list[str]) -> str:
    shown = "\n".join(f"- {problem}" for problem in problems[: settings.MAXIMUM_PROBLEMS_SENT_TO_AGENT])
    return (
        f"The last round did not produce an accepted deck. Problems:\n{shown}\n"
        f"Change only what these problems name, with edit_file on {settings.AGENT_OUTLINE_PATH}, "
        "then call build_deck once. Several edits may share a message; build_deck must be alone in its message."
    )


def _explain_no_build(gate: BuildGate, checked_problems: list[str]) -> list[str]:
    """Why this round built nothing, and what the last check that did run found."""
    reasons = [NEVER_BUILT]
    reasons += [reason for reason in (gate.last_refusal, gate.round_stop_reason) if reason]
    broken = gate.find_broken_outline()
    if broken and not any(broken in reason for reason in reasons):
        reasons.append(broken)
    if not gate.skill_reading.is_complete:
        reasons.append("SKILL.md was not read to its end")
    return reasons + checked_problems


def _start_run_folder(workspace: Path) -> Path:
    """An outline left by an earlier run is moved away, so a new outline is surely from this run."""
    output = resolve_inside_workspace(settings.OUTPUT_FOLDER_NAME, workspace)
    output.mkdir(parents=True, exist_ok=True)
    name = f"run_{datetime.now():%Y%m%d_%H%M%S}"
    folder, number = output / name, 1
    while folder.exists():
        number += 1
        folder = output / f"{name}_{number}"
    folder.mkdir()
    old_outline = workspace / settings.DEFAULT_OUTLINE_FILE_NAME
    if old_outline.exists():
        shutil.move(old_outline, folder / settings.PREVIOUS_OUTLINE_FILE_NAME)
    return folder
