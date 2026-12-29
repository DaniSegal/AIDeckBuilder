import pytest

from deck_machine.example_safety import find_missing_imports, find_unsafe_code, find_unsafe_types, is_python


def test_simple_code_is_safe():
    assert find_unsafe_code("from typing import TypedDict\nprint(1)", "code") == []


def test_text_that_is_not_python_is_explained():
    [problem] = find_unsafe_code("What is lab2 about?", "code_input")
    assert "code_input of a measured slide must be Python lines" in problem
    assert not is_python("What is lab2 about?")
    assert find_missing_imports("What is lab2 about?") == []


def test_a_missing_name_is_named():
    [problem] = find_missing_imports("from langgraph.graph import StateMachine")
    assert "has no 'StateMachine'" in problem


@pytest.mark.parametrize("code", [
    'from pydantic import BaseModel\nA = type("A", (BaseModel,), {"__annotations__": {"x": "int"}})',
    'class Lab:\n    def __class_getitem__(cls, key):\n        return "int"\nx: Lab[int]',
    'from typing import TypedDict\nS = TypedDict\nS("S2", {"a": "int"})',
    'from typing import TypedDict as S\nS("S2", {"a": "int"})',
    'match "int":\n    case __class_getitem__:\n        pass',
])
def test_text_cannot_be_turned_into_a_type_another_way(code):
    assert find_unsafe_code(code, "code") + find_unsafe_types(code)


def test_the_usual_special_methods_and_typed_dict_classes_are_allowed():
    code = (
        "from typing import TypedDict\nclass State(TypedDict):\n    n: int\n"
        "class Lab:\n    def __init__(self):\n        self.n = 1\n"
    )
    assert find_unsafe_code(code, "code") + find_unsafe_types(code) == []
