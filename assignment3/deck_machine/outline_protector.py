"""A writing tool must not leave a good outline broken, and a broken one must be repairable."""

from pathlib import Path

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage

from deck_machine import settings
from deck_machine.agent_guard import WRITING_TOOL_NAMES
from deck_machine.build_gate import BuildGate
from deck_machine.slide_format import find_json_problem


class OutlineProtector(AgentMiddleware):
    """Runs after the guard allowed the call, inside the lock of one tool call at a time."""

    def __init__(self, gate: BuildGate):
        super().__init__()
        self.gate = gate

    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        if call["name"] not in WRITING_TOOL_NAMES:
            return handler(request)
        outline = self.gate.workspace / settings.DEFAULT_OUTLINE_FILE_NAME
        before = outline.read_bytes() if outline.is_file() else None
        problem_before = None if before is None else find_outline_problem(before)
        result = self._write(request, handler, outline, before, problem_before)
        if not isinstance(result, ToolMessage) or result.status == "error":
            return result
        return self._judge(result, outline, before, problem_before)

    def _write(self, request, handler, outline: Path, before: bytes | None, problem_before: str | None):
        """write_file may replace a broken outline, and in a fix round any outline."""
        may_replace = problem_before is not None or self.gate.log.round > 1
        if request.tool_call["name"] == "write_file" and before is not None and may_replace:
            outline.unlink()  # the library refuses to write over a file
        try:
            return handler(request)
        finally:
            if before is not None and not outline.exists():
                outline.write_bytes(before)

    def _judge(self, result: ToolMessage, outline: Path, before: bytes | None, problem_before: str | None):
        problem = find_outline_problem(outline.read_bytes())
        if problem is None:
            return _add_note(result, "The outline is valid JSON now.") if problem_before else result
        # The log gets the position only: the rest of the message quotes the outline.
        position = problem.split(", near")[0]
        if before is not None and problem_before is None:
            outline.write_bytes(before)
            self.gate.log.record("edit_undone", tool=result.name, reason=position)
            return ToolMessage(
                content=(
                    f"Error: nothing was changed, because the outline would no longer be valid JSON. "
                    f"{problem}. Send it again with the exact text: change whole lines, and do not add "
                    "brackets, braces or commas that the file already has."
                ),
                name=result.name, tool_call_id=result.tool_call_id, status="error",
            )
        self.gate.log.record("invalid_outline_written", tool=result.name, reason=position)
        return _add_note(result, f"But repair it before build_deck. {problem}")


def find_outline_problem(content: bytes) -> str | None:
    """Why the content is not an outline in readable JSON, or None."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "The outline is not UTF-8 text"
    return find_json_problem(text, "The outline")


def _add_note(result: ToolMessage, note: str) -> ToolMessage:
    return result.model_copy(update={"content": f"{result.text}. {note}"})
