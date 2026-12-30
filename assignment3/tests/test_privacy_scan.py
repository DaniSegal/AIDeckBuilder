import pytest

from deck_machine.privacy_scan import find_private_kinds

# The fake values are put together here, so that the scan of the tests does not find them.
KEY = "something that looks like a secret key"
EMAIL = "an email address"
PATH = "a path of a computer's own folders"


@pytest.mark.parametrize(("text", "kind"), [
    ("ghp_" + "a1" * 18, KEY),
    ("github_" + "pat_" + "a1" * 20, KEY),
    ("AIza" + "b" * 35, KEY),
    ("AKIA" + "ABCD1234" * 2, KEY),
    ("sk-" + "proj-abcdefghijklmnop", KEY),
    ("write to someone" + "@example.org today", EMAIL),
    ("D:" + "\\work\\secret\\file", PATH),
    ("C:" + "/Users/nobodyreal", PATH),
    ("/home" + "/nobodyreal/x", PATH),
])
def test_private_content_is_found(text, kind):
    assert find_private_kinds(text) == [kind]


@pytest.mark.parametrize("text", [
    "Co-Authored-By: Claude <noreply@anthropic.com>",
    "https://docs.langchain.com/oss/python/users/x",
    "@tool and langchain.tools",
    r"(?i:\bplaceholder\b) and if a:\n    pass",
    "C:\\Users\\somebody\\x",
])
def test_attribution_code_and_known_fake_values_are_allowed(text):
    assert find_private_kinds(text) == []


def test_only_a_whole_fake_value_is_allowed():
    assert find_private_kinds("C:" + "\\Users\\somebody\\x\\more") == [PATH]
