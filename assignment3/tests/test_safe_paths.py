import pytest

from deck_machine.safe_paths import UnsafePathError, check_output_name, resolve_inside_workspace


@pytest.mark.parametrize(
    "name",
    [
        "", " ", "..", "../deck.pptx", "..\\deck.pptx", "folder/deck.pptx", "folder\\deck.pptx",
        "C:\\deck.pptx", "C:deck.pptx", "/deck.pptx", "\\\\server\\share\\deck.pptx",
        "deck.pptx:stream", "CON.pptx", "nul.pptx", "Com1.pptx", "LPT9 .pptx", "deck.pptx.",
        "deck.pptx ", "deck?.pptx", "deck\0.pptx", "deck.exe", ".pptx", "a" * 200 + ".pptx",
    ],
)
def test_unsafe_output_names_are_rejected(name):
    with pytest.raises(UnsafePathError):
        check_output_name(name)


@pytest.mark.parametrize("name", ["deck.pptx", "מצגת ארבע רמות.pptx", "console-2.PPTX"])
def test_plain_file_names_are_accepted(name):
    assert check_output_name(name) == name


def test_a_path_inside_the_workspace_is_resolved(tmp_path):
    assert resolve_inside_workspace("outline.json", tmp_path) == tmp_path.resolve() / "outline.json"
    assert resolve_inside_workspace(tmp_path / "a" / "b.json", tmp_path) == tmp_path.resolve() / "a" / "b.json"


@pytest.mark.parametrize(
    "path",
    ["../outline.json", "a/../../outline.json", "/outline.json", "C:\\Windows\\win.ini", "\\\\server\\share\\x", ""],
)
def test_a_path_leaving_the_workspace_is_rejected(tmp_path, path):
    with pytest.raises(UnsafePathError):
        resolve_inside_workspace(path, tmp_path / "workspace")


def test_a_neighbour_folder_with_the_same_prefix_is_outside(tmp_path):
    with pytest.raises(UnsafePathError):
        resolve_inside_workspace(tmp_path / "workspace-other" / "x.json", tmp_path / "workspace")
