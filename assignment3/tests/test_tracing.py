import langsmith
import pytest
from langsmith.utils import get_env_var, tracing_is_enabled
from scripted_model import ScriptedModel, say

from deck_machine.fix_loop import create_deck
from deck_machine.tracing import switch_off_tracing


@pytest.fixture
def tracing_asked_for(monkeypatch):
    """As if .env turned tracing on."""
    for name in ("LANGSMITH_TRACING", "LANGSMITH_TRACING_V2"):
        monkeypatch.setenv(name, "true")
    langsmith.configure(enabled=None)
    get_env_var.cache_clear()
    assert tracing_is_enabled()
    yield
    langsmith.configure(enabled=None)
    get_env_var.cache_clear()


def test_tracing_is_switched_off(tracing_asked_for):
    switch_off_tracing()
    assert not tracing_is_enabled()


def test_a_run_switches_tracing_off_itself(tracing_asked_for, agent_workspace):
    create_deck(ScriptedModel(replies=[say("No.")]), agent_workspace)
    assert not tracing_is_enabled()
