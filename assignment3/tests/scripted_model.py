"""A chat model that plays a written script of tool calls. No network, no cost."""

import itertools
import json
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from deck_machine import settings

_call_numbers = itertools.count(1)


class ScriptedModel(BaseChatModel):
    """Replies with the next item of the script. An exception in the script is raised."""

    replies: list[Any]
    offered_tools: list[list[str]] = []
    received: list[list[Any]] = []

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **options):
        self.offered_tools.append([tool["name"] if isinstance(tool, dict) else tool.name for tool in tools])
        return self

    def _generate(self, messages, stop=None, run_manager=None, **options):
        self.received.append(list(messages))
        reply = self.replies.pop(0) if self.replies else say("Nothing more to do.")
        if isinstance(reply, BaseException):
            raise reply
        return ChatResult(generations=[ChatGeneration(message=reply)])


def say(text: str) -> AIMessage:
    return AIMessage(content=text)


def call(tool_name: str, **arguments) -> AIMessage:
    tool_call = {"name": tool_name, "args": arguments, "id": f"call_{next(_call_numbers)}"}
    return AIMessage(content="", tool_calls=[tool_call])


def read_skill(**arguments) -> AIMessage:
    return call("read_file", file_path=settings.SKILL_PATH, **({"limit": 1000} | arguments))


def write_outline(outline: dict) -> AIMessage:
    content = json.dumps(outline, ensure_ascii=False, indent=1)
    return call("write_file", file_path=settings.AGENT_OUTLINE_PATH, content=content)


def build(spec_path: str = settings.AGENT_OUTLINE_PATH) -> AIMessage:
    return call("build_deck", spec_path=spec_path, output_name="deck.pptx")
