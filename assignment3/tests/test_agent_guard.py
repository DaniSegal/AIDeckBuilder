import pytest

from deck_machine.agent_guard import find_refusal


@pytest.mark.parametrize("tool_name, arguments", [
    ("write_file", {"file_path": "/outline.json"}),
    ("edit_file", {"file_path": "outline.json"}),
    ("read_file", {"file_path": "/brief.json"}),
    ("build_deck", {}),
])
def test_allowed_calls(tool_name, arguments):
    assert find_refusal(tool_name, arguments) is None


@pytest.mark.parametrize("tool_name, arguments", [
    ("write_file", {"file_path": "/brief.json"}),
    ("write_file", {}),
    ("write_file", {"file_path": 5}),
    ("edit_file", {"file_path": "../outline.json"}),
    ("task", {}),
    ("execute", {}),
])
def test_refused_calls(tool_name, arguments):
    assert find_refusal(tool_name, arguments)
