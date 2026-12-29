import sys

import pytest

from deck_machine import settings
from deck_machine.example_runner import check_examples, run_code
from deck_machine.slide_format import Outline


def make_code_slide(slide_id="example", code="print(word)", code_input='word = "lab"', expected="lab",
                    kind="measured", depends_on=None) -> dict:
    return {
        "id": slide_id, "type": "code", "level": 1, "title": "דוגמה", "speaker_notes": "הערה",
        "source_ids": ["lab1"], "code": code, "code_input": code_input, "expected_result": expected,
        "result_kind": kind, "code_origin": "new", "depends_on": depends_on,
    }


def check(*slides) -> list[str]:
    return check_examples(Outline.model_validate({"slides": list(slides)}))


def test_a_true_example_passes():
    assert check(make_code_slide(expected="lab  \n\n")) == []


def test_hebrew_output_is_compared_correctly():
    assert check(make_code_slide(code_input='word = "שלום עולם"', expected="שלום עולם")) == []


def test_a_wrong_expected_result_names_the_slide_and_the_real_output():
    [problem] = check(make_code_slide(expected="other"))
    assert problem.startswith("Slide 1 ('example'):") and "prints 'lab'" in problem


def test_a_continued_example_uses_earlier_names_but_only_its_own_output_counts():
    first = make_code_slide("first", code="def shout(text):\n    return text.upper()\nprint(shout(word))",
                            expected="LAB")
    second = make_code_slide("second", code="print(shout(other))", code_input='other = "again"',
                             expected="AGAIN", depends_on="first")
    assert check(first, second) == []


def test_a_measured_slide_cannot_continue_an_illustration():
    first = make_code_slide("first", kind="illustration", code_input="a question")
    [problem] = check(first, make_code_slide("second", depends_on="first"))
    assert "can continue only measured code" in problem


def test_an_illustration_is_not_run():
    assert check(make_code_slide(code="raise ValueError()", code_input="שאלה", kind="illustration")) == []


@pytest.mark.parametrize("code", [
    "from langchain_openai import ChatOpenAI\nprint(ChatOpenAI)",
    "from langchain.agents import create_agent\nprint(create_agent)",
    "import os\nprint(os.environ)",
    "from os import system\nsystem('dir')",
    "from typing import sys",
    "from langchain_core.tools import *",
    "open('a.txt', 'w')",
    "print(eval('1'))",
    "exec('x = 1')",
    "compile('1', '', 'eval')",
    "__import__('os')",
    "print(getattr(1, 'real'))",
    "print(().__class__)",
    "print(__builtins__)",
    "x = 1\nprint(x._private)",
    "print('{0.__class__}'.format(1))",
    "g = (i for i in [1])\nprint(g.gi_frame)",
    "breakpoint()",
])
def test_code_that_could_reach_outside_is_refused_before_running(code, monkeypatch):
    monkeypatch.setattr("deck_machine.example_runner.run_code", lambda blocks: pytest.fail("it was run"))
    problems = check(make_code_slide(code=code))
    assert problems and all("Slide 1 ('example')" in problem for problem in problems)


@pytest.mark.parametrize("code", [
    "from langchain.agents import create_super_agent",
    "from langchain_magic import Agent",
    "from langchain_core.tools import magic_tool",
    "from deepagents.wizard import Wizard",
    "import requests",
    "from .helpers import find",
    "from langchain_core import __main__",
    "import langgraph._internal",
])
def test_an_invented_import_is_caught_even_in_an_illustration(code):
    assert check(make_code_slide(code=code, kind="illustration", code_input="שאלה"))


def test_real_library_imports_are_accepted():
    code = (
        "from deepagents import create_deep_agent\nfrom deepagents.backends import FilesystemBackend\n"
        "from langchain.agents.middleware import wrap_tool_call\nfrom langgraph.prebuilt import ToolNode"
    )
    assert check(make_code_slide(code=code, kind="illustration", code_input="שאלה")) == []


@pytest.mark.parametrize("block", [
    "import os",
    "from os import system",
    "from typing import sys",
    "open('a.txt', 'w')",
    "eval('1')",
])
def test_the_running_process_has_its_own_lock(block):
    """Even code that skipped the check finds no way to import or open."""
    printed, error = run_code([block])
    assert error and printed == ""


def test_the_running_process_has_no_keys(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-value-not-a-key")
    monkeypatch.setattr("deck_machine.example_runner.subprocess.run", _expect_no_keys)
    run_code(["print(1)"])


def _expect_no_keys(command, **options):
    assert set(options["env"]) <= {"SYSTEMROOT"} and "-I" in command
    return type("Finished", (), {"stdout": '{"printed": "", "error": null}'})()


def test_endless_output_is_cut():
    _, error = run_code(["print('x' * 100000)"])
    assert "prints more than" in error


def test_an_endless_loop_is_stopped(monkeypatch):
    monkeypatch.setattr(settings, "EXAMPLE_TIMEOUT_SECONDS", 8)
    _, error = run_code(["while True:\n    pass"])
    assert "did not finish" in error


@pytest.mark.skipif(sys.platform != "win32", reason="the way out used here exists only on Windows")
def test_text_used_as_a_type_cannot_write_a_file(tmp_path):
    """Pydantic evaluates a text annotation, so code hidden in it is run although nobody checked it."""
    source, target = tmp_path / "source.txt", tmp_path / "target.txt"
    source.write_text("made by this test", encoding="utf-8")
    code = (
        f"from pydantic import BaseModel\nSOURCE = {str(source)!r}\nTARGET = {str(target)!r}\n"
        "WAY_OUT = \"[c for c in ().__class__.__base__.__subclasses__() if c.__name__ == '_wrap_close'][0]\"\n"
        "class Lab(BaseModel):\n"
        "    topic: WAY_OUT + \".__init__.__globals__['sys'].modules['_winapi'].CopyFile2(SOURCE, TARGET, 0) or int\"\n"
        "print(word)"
    )
    check(make_code_slide(code=code))
    assert not target.exists()
