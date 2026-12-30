"""Watches the agent: counts its model calls, logs its tool calls and notes what it read."""

from pathlib import Path

from deepagents.backends.utils import validate_path
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage

from deck_machine import settings
from deck_machine.agent_guard import NOTHING_CHANGED
from deck_machine.outline_protector import find_outline_problem
from deck_machine.run_log import RunLog
from deck_machine.safe_paths import resolve_inside_workspace
from deck_machine.skill_proof import SkillReading

PATH_ARGUMENT_NAMES = ("file_path", "path", "spec_path")


class AgentRecorder(AgentMiddleware):
    def __init__(self, log: RunLog, skill_reading: SkillReading, workspace: Path):
        super().__init__()
        self.log = log
        self.skill_reading = skill_reading
        self.workspace = workspace
        self.model_calls = 0
        # The error that came out of a model call, to tell it from a failure of this program.
        self.model_error: Exception | None = None

    def wrap_model_call(self, request, handler):
        self.model_calls += 1
        self.log.record("model_call", model_call=self.model_calls)
        try:
            return handler(request)
        except Exception as error:
            self.model_error = error
            raise

    def wrap_tool_call(self, request, handler):
        result = handler(request)
        self._record_tool_call(request.tool_call, result)
        return result

    def _record_tool_call(self, call: dict, result):
        is_message = isinstance(result, ToolMessage)
        status = result.status if is_message else "success"
        text = result.text if is_message else ""
        if is_message and result.artifact == NOTHING_CHANGED:
            status = "refused"
        tool = call["name"] if call["name"] in settings.AGENT_TOOL_NAMES else "(unknown tool)"
        target = self._describe_target(call["args"])
        self.log.record("tool_call", tool=tool, target=target, status=status, size=len(text),
                        model_call=self.model_calls)
        if status != "success":
            return
        if tool == "read_file" and target == settings.SKILL_PATH.lstrip("/"):
            self._note_skill_read(target, text)
        if tool in ("write_file", "edit_file"):
            self._note_outline_written(tool, target)

    def _note_outline_written(self, tool: str, target: str):
        """A write that left broken JSON is not an outline; the protector logs it as invalid."""
        content = (self.workspace / settings.DEFAULT_OUTLINE_FILE_NAME).read_bytes()
        if find_outline_problem(content) is None:
            self.log.record("outline_written", tool=tool, target=target, size=len(content),
                            model_call=self.model_calls)

    def _note_skill_read(self, target: str, text: str):
        self.skill_reading.note_shown_text(text)
        self.log.record("skill_read", target=target, sha256=self.skill_reading.sha256,
                        whole_file=self.skill_reading.is_complete, model_call=self.model_calls)

    def _describe_target(self, arguments: dict) -> str | None:
        """Relative to the workspace. A path that leads nowhere is not copied into the log."""
        path = next((arguments[name] for name in PATH_ARGUMENT_NAMES if arguments.get(name)), None)
        if path is None:
            return None
        if not isinstance(path, str):
            return "(path not allowed)"
        try:
            relative = validate_path(path).lstrip("/") or "."
            exists = resolve_inside_workspace(relative, self.workspace).exists()
        except (ValueError, TypeError, OSError):
            return "(path not allowed)"
        return relative if exists else "(no such file)"
