"""May the agent build now? One build per round, and only after the whole Skill was read."""

import threading
from pathlib import Path

from deck_machine import settings
from deck_machine.powerpoint_builder import BuildResult, build_deck
from deck_machine.run_log import RunLog
from deck_machine.safe_paths import check_output_name, resolve_inside_workspace
from deck_machine.skill_proof import SkillReading
from deck_machine.slide_format import find_json_problem, read_text_file


class BuildGate:
    def __init__(self, workspace: Path, skill_reading: SkillReading, log: RunLog):
        self.workspace = workspace
        self.skill_reading = skill_reading
        self.log = log
        self.folder: Path | None = None
        self.result: BuildResult | None = None
        self.last_refusal: str | None = None
        self.refusals_in_row = 0
        self._lock = threading.Lock()

    @property
    def is_built(self) -> bool:
        """True when this round already has an accepted deck."""
        return self.result is not None and self.result.status == "success"

    @property
    def round_stop_reason(self) -> str | None:
        """Why the agent may not go on in this round, so refusals cannot use up all the model calls."""
        if self.refusals_in_row < settings.MAXIMUM_REFUSED_BUILDS:
            return None
        return f"the round was stopped after {self.refusals_in_row} refused build_deck calls in a row"

    def start_round(self, folder: Path):
        self.folder = folder
        self.result = None
        self.last_refusal = None
        self.refusals_in_row = 0

    def build(self, spec_path: str, output_name: str) -> dict:
        """A refused call does not use up the round's build."""
        with self._lock:
            if refusal := self._find_refusal(spec_path, output_name):
                return self.refuse(*refusal)
            return self._build(output_name)

    def _build(self, output_name: str) -> dict:
        self.refusals_in_row = 0
        self.log.record("build_deck_called", tool="build_deck", target=settings.DEFAULT_OUTLINE_FILE_NAME)
        self.result = build_deck(settings.DEFAULT_OUTLINE_FILE_NAME, output_name, self.workspace, self.folder)
        self.log.record("check_result", status=self.result.status, size=len(self.result.problems))
        return {
            "status": self.result.status,
            "path": self.result.file_path,
            "slide_count": self.result.slide_count,
            "problems": self.result.problems[: settings.MAXIMUM_PROBLEMS_SENT_TO_AGENT],
        }

    def find_broken_outline(self) -> str | None:
        """Where the JSON of an existing outline is broken. None when it is fine or not there."""
        if not (self.workspace / settings.DEFAULT_OUTLINE_FILE_NAME).is_file():
            return None
        problem = self._find_outline_problem()
        return problem[1] if problem else None

    def refuse(self, reason: str, explanation: str) -> dict:
        """The log gets the short reason only: the explanation can quote the outline."""
        self.log.record("build_deck_called", tool="build_deck", status="refused", reason=reason)
        self.last_refusal = f"build_deck was refused: {explanation}"
        self.refusals_in_row += 1
        if self.refusals_in_row == settings.MAXIMUM_REFUSED_BUILDS:
            self.log.record("round_stopped", reason=self.round_stop_reason)
        return {"status": "refused", "path": None, "slide_count": 0, "problems": [explanation]}

    def _find_refusal(self, spec_path: str, output_name: str) -> tuple[str, str] | None:
        if not self.skill_reading.is_complete:
            return "skill not read", self.skill_reading.describe_missing()
        if self.result is not None:
            return "already built", "build_deck was already called in this round. Stop now and report the result"
        if problem := self._find_path_problem(spec_path):
            return "wrong outline path", problem
        try:
            check_output_name(output_name)
        except ValueError as error:
            return "bad output name", str(error)
        return self._find_outline_problem()

    def _find_path_problem(self, spec_path: str) -> str | None:
        # A single leading "/" is the agent's root. Anything else is judged as it is written.
        relative = spec_path[1:] if spec_path.startswith("/") and not spec_path.startswith("//") else spec_path
        try:
            requested = resolve_inside_workspace(relative, self.workspace)
        except ValueError as error:
            return str(error)
        if requested != resolve_inside_workspace(settings.DEFAULT_OUTLINE_FILE_NAME, self.workspace):
            return f"build_deck builds only {settings.AGENT_OUTLINE_PATH}"
        return None

    def _find_outline_problem(self) -> tuple[str, str] | None:
        try:
            text = read_text_file(self.workspace / settings.DEFAULT_OUTLINE_FILE_NAME, "Outline file")
        except ValueError as error:
            return "outline cannot be read", str(error)
        if problem := find_json_problem(text, "The outline"):
            return "outline is not JSON", problem
        return None
