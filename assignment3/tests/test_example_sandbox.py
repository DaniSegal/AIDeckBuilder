import os
import sys

import pytest

from deck_machine.example_sandbox import block_outside_actions, make_builtins


@pytest.mark.parametrize("event, arguments", [
    ("socket.connect", (None, ("example.com", 443))),
    ("subprocess.Popen", ("cmd",)),
    ("os.system", ("dir",)),
    ("os.remove", ("a.txt",)),
    ("open", ("notes.txt", "r", 0)),
    ("open", (os.path.join(sys.prefix, "new.txt"), "w", 0)),
])
def test_outside_actions_are_blocked(event, arguments):
    with pytest.raises(PermissionError):
        block_outside_actions(event, arguments)


def test_reading_a_library_file_is_allowed():
    block_outside_actions("open", (os.__file__, "r", 0))


def test_the_example_has_no_dangerous_builtins():
    assert not {"open", "eval", "exec", "getattr", "input"} & set(make_builtins({}))


def test_opening_a_library_file_for_writing_is_blocked_without_a_mode():
    """os.open gives no mode, only flags."""
    path = os.path.join(sys.prefix, "new.txt")
    with pytest.raises(PermissionError):
        block_outside_actions("open", (path, None, os.O_WRONLY | os.O_CREAT))


@pytest.mark.parametrize("event", ["_winapi.CopyFile2", "winreg.OpenKey", "sqlite3.connect", "an.unknown.event"])
def test_an_event_that_is_not_on_the_list_is_blocked(event):
    with pytest.raises(PermissionError):
        block_outside_actions(event, ())


def test_only_library_folders_may_be_listed(tmp_path):
    block_outside_actions("os.listdir", (sys.prefix,))
    with pytest.raises(PermissionError):
        block_outside_actions("os.scandir", (str(tmp_path),))
