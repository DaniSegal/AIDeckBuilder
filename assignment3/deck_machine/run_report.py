"""Saves one report for every round and one for the whole run."""

import json
import platform
import shutil
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

from deck_machine import settings
from deck_machine.file_hashes import hash_file
from deck_machine.skill_proof import check_skill_proof


class RunReport:
    def __init__(self, folder: Path, workspace: Path, model):
        self.folder = folder
        self.workspace = workspace
        self.model_name = getattr(model, "model_name", None) or type(model).__name__
        self.started = _read_clock()
        # Taken at the start: these are the files the agent is about to read.
        self.input_hashes = {
            name: hash_file(workspace / name) for name in settings.RUN_INPUT_FILE_NAMES if (workspace / name).is_file()
        }
        self.round_count = 0
        self._previous_slides: dict[str, dict] | None = None
        self._previous_problems: list[str] = []
        self._built_outline: Path | None = None

    def save_round(
        self,
        number: int,
        round_folder: Path,
        result,
        was_built: bool,
        stop_reason: str | None,
        round_stop_reason: str | None = None,
    ):
        self.round_count = number
        outline = self.workspace / settings.DEFAULT_OUTLINE_FILE_NAME
        copy = round_folder / settings.OUTLINE_COPY_FILE_NAME
        if outline.is_file() and not copy.exists():
            shutil.copy(outline, copy)
        if was_built:
            self._built_outline = copy
        slides = _read_slides_by_id(copy)
        _save_json(round_folder / settings.ROUND_REPORT_FILE_NAME, {
            "round": number,
            "status": result.status,
            "build_deck_ran": was_built,
            "deck": result.file_path,
            "slide_count": result.slide_count,
            "failed_checks": result.problems,
            "changes_since_previous_outline": _describe_changes(self._previous_slides, slides),
            "recheck": _compare_problems(self._previous_problems, result.problems) if number > 1 else None,
            "stop_reason": stop_reason,
            "round_stop_reason": round_stop_reason,
        })
        self._previous_slides = slides
        self._previous_problems = result.problems

    def save_final(
        self, status: str, stop_reason: str | None, problems: list[str], recorder, agent
    ) -> list[str]:
        """Returns the warnings: things that did not fail the deck but should be seen."""
        skill_proof = check_skill_proof(self._built_outline, recorder.skill_reading)
        warnings = _list_warnings(status, skill_proof)
        _save_json(self.folder / settings.RUN_REPORT_FILE_NAME, {
            "status": status,
            "stop_reason": stop_reason,
            "rounds": self.round_count,
            "remaining_problems": problems,
            "warnings": warnings,
            "model_calls": recorder.model_calls,
            "model_call_limit": settings.MAXIMUM_MODEL_CALLS,
            "evaluator_calls": 0,
            "tokens": _count_tokens(agent, self.folder.name),
            "skill_proof": skill_proof,
            "input_sha256": self.input_hashes,
            "model": self.model_name,
            "python_version": platform.python_version(),
            "library_versions": {name: metadata.version(name) for name in settings.REPORTED_LIBRARIES},
            "started": self.started,
            "finished": _read_clock(),
        })
        return warnings


def _list_warnings(status: str, skill_proof: dict) -> list[str]:
    if status != "success" or skill_proof["followed"]:
        return []
    return [f"The deck passed, but it does not follow the Skill's proof rule: {skill_proof['rule']}"]


def _read_slides_by_id(outline_file: Path) -> dict[str, dict] | None:
    """None when there is no outline, or it is too broken to compare."""
    try:
        slides = json.loads(outline_file.read_text(encoding="utf-8-sig"))["slides"]
        return {str(slide["id"]): slide for slide in slides}
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None


def _describe_changes(before: dict | None, after: dict | None) -> dict | str:
    if before is None or after is None:
        return "there is no earlier readable outline to compare with"
    return {
        "added": [slide_id for slide_id in after if slide_id not in before],
        "removed": [slide_id for slide_id in before if slide_id not in after],
        "changed": {
            slide_id: sorted(
                name for name in {*before[slide_id], *slide} if before[slide_id].get(name) != slide.get(name)
            )
            for slide_id, slide in after.items()
            if slide_id in before and before[slide_id] != slide
        },
    }


def _compare_problems(before: list[str], after: list[str]) -> dict:
    return {
        "fixed": [problem for problem in before if problem not in after],
        "still_failing": [problem for problem in after if problem in before],
        "new": [problem for problem in after if problem not in before],
    }


def _count_tokens(agent, thread_id: str) -> dict | None:
    messages = agent.get_state({"configurable": {"thread_id": thread_id}}).values.get("messages", [])
    usages = [usage for message in messages if (usage := getattr(message, "usage_metadata", None))]
    if not usages:
        return None
    return {name: sum(usage[name] for usage in usages) for name in ("input_tokens", "output_tokens", "total_tokens")}


def _save_json(file_path: Path, content: dict):
    text = json.dumps(content, ensure_ascii=False, indent=2)
    file_path.write_bytes(text.encode("utf-8", "backslashreplace"))


def _read_clock() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
