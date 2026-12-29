"""What the agent may do: a fixed set of tools, one tool call at a time, and writing one file only."""

import threading

from deepagents.backends.utils import validate_path
from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.messages import AIMessage, ToolMessage

from deck_machine import settings
from deck_machine.build_gate import BuildGate

WRITING_TOOL_NAMES = ("write_file", "edit_file")
# Marks a refusal that is not an error: the call was fine, but it changed nothing.
NOTHING_CHANGED = "nothing changed"


class OneToolCallAtATime(AgentMiddleware):
    """LangChain runs the calls of one message in parallel, and two edits of one file lose text.

    It is the outermost middleware, so the lock also covers what the others do with each result.
    """

    def __init__(self):
        super().__init__()
        self._lock = threading.Lock()

    def wrap_tool_call(self, request, handler):
        with self._lock:
            return handler(request)


class AgentGuard(AgentMiddleware):
    def __init__(self, gate: BuildGate):
        super().__init__()
        self.gate = gate

    @hook_config(can_jump_to=["end"])
    def before_model(self, state, runtime):
        return {"jump_to": "end"} if self.gate.round_stop_reason else None

    def wrap_model_call(self, request, handler):
        tools = [tool for tool in request.tools if getattr(tool, "name", None) in settings.AGENT_TOOL_NAMES]
        return handler(request.override(tools=tools))

    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        if refusal := find_refusal(call["name"], call["args"]):
            return _answer(call, f"Error: {refusal}", status="error")
        if refusal := _find_company_refusal(request):
            self.gate.refuse("not alone in its message", refusal)
            return _answer(call, f"Error: {refusal}", status="error")
        if call["name"] in WRITING_TOOL_NAMES and self.gate.is_built:
            text = "Not written: the deck of this round is already built. Stop now and report the result"
            return _answer(call, text, artifact=NOTHING_CHANGED)
        return handler(request)


def find_refusal(tool_name: str, arguments: dict) -> str | None:
    if tool_name not in settings.AGENT_TOOL_NAMES:
        return f"the tool '{tool_name[:40]}' is not available"
    if tool_name in WRITING_TOOL_NAMES and not _is_the_outline(arguments.get("file_path")):
        return f"permission denied: the only file you may write is {settings.AGENT_OUTLINE_PATH}"
    return None


def _find_company_refusal(request) -> str | None:
    """The calls of one message have no guaranteed order, so a build may not share it with other tools."""
    call = request.tool_call
    if call["name"] != "build_deck":
        return None
    for message in reversed(request.state["messages"]):
        calls = message.tool_calls if isinstance(message, AIMessage) else []
        if any(other["id"] == call["id"] for other in calls):
            if any(other["name"] != "build_deck" for other in calls):
                return "build_deck must be alone in its message. Send it again, by itself"
            break
    return None


def _answer(call: dict, text: str, **fields) -> ToolMessage:
    return ToolMessage(content=text, name=call["name"], tool_call_id=call["id"], **fields)


def _is_the_outline(file_path) -> bool:
    if not isinstance(file_path, str):
        return False
    try:
        return validate_path(file_path) == settings.AGENT_OUTLINE_PATH
    except ValueError:
        return False
