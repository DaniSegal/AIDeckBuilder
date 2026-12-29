"""The one Deep Agent and its build_deck tool."""

from pathlib import Path

from deepagents import (
    FilesystemPermission,
    GeneralPurposeSubagentProfile,
    HarnessProfile,
    create_deep_agent,
    register_harness_profile,
)
from deepagents.backends import FilesystemBackend
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

from deck_machine import settings
from deck_machine.agent_guard import AgentGuard, OneToolCallAtATime
from deck_machine.agent_recorder import AgentRecorder
from deck_machine.build_gate import BuildGate
from deck_machine.outline_protector import OutlineProtector

SYSTEM_PROMPT = (
    f"You create one Hebrew PowerPoint presentation. Use the skill '{settings.SKILL_NAME}': "
    f"read its whole SKILL.md first, then follow it. Your order is in /{settings.BRIEF_FILE_NAME}."
)


def create_deck_agent(model: BaseChatModel, workspace: Path, gate: BuildGate, recorder: AgentRecorder):
    """The call limit counts all invocations of one thread, so it covers every fix round together."""
    _remove_unused_abilities(model)
    return create_deep_agent(
        model=model,
        tools=[create_build_tool(gate)],
        system_prompt=SYSTEM_PROMPT,
        backend=FilesystemBackend(root_dir=workspace, virtual_mode=True),
        skills=[settings.SKILLS_FOLDER],
        permissions=list_permissions(),
        middleware=[
            OneToolCallAtATime(),
            recorder,
            AgentGuard(gate),
            OutlineProtector(gate),
            ModelCallLimitMiddleware(thread_limit=settings.MAXIMUM_MODEL_CALLS, exit_behavior="error"),
        ],
        checkpointer=InMemorySaver(),
    )


def create_model() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.MODEL_NAME,
        timeout=settings.MODEL_TIMEOUT_SECONDS,
        max_retries=settings.MODEL_MAXIMUM_RETRIES,
    )


def create_build_tool(gate: BuildGate):
    @tool
    def build_deck(spec_path: str, output_name: str) -> dict:
        """Build one complete deck from the outline and check it.

        spec_path is /outline.json. output_name is a file name only, ending in .pptx.
        Returns the status, the deck path, the slide count and every problem found.
        """
        return gate.build(spec_path, output_name)

    return build_deck


def list_permissions() -> list[FilesystemPermission]:
    """The first matching rule wins. '**' skips names that start with a dot, so they are listed too."""
    return [
        FilesystemPermission(operations=["write"], paths=[settings.AGENT_OUTLINE_PATH], mode="allow"),
        FilesystemPermission(operations=["write"], paths=["/**", "/**/.*", "/**/.*/**"], mode="deny"),
    ]


def _remove_unused_abilities(model: BaseChatModel):
    """No 'task' helper and no summaries: both would call the model outside the counted limit."""
    register_harness_profile(
        model._get_ls_params()["ls_provider"],
        HarnessProfile(
            general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False),
            excluded_middleware=frozenset({"SummarizationMiddleware"}),
            excluded_tools=frozenset({"execute"}),
        ),
    )
