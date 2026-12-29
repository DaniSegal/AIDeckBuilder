import ast

import pytest

from deck_machine.type_safety import find_text_types


def find(code: str) -> list[str]:
    return find_text_types(ast.parse(code))


@pytest.mark.parametrize("code", [
    'x: "int"',
    'def f(a: "int"): pass',
    'def f() -> "int": pass',
    'T = "int"\nx: T',
    'T = "int"\nx: list[T]',
    'x: "i" + "nt"',
    'x: D["k"]',
    'class A:\n    t = "int"\nx: A.t',
    'class A: pass\nA = "int"\nx: A',
    'from typing import Optional\nx: Optional["int"]',
    'from typing import Annotated\nx: Annotated["int", 1]',
    'from typing import TypedDict\nS = TypedDict("S", {"a": "int"})',
    'from langgraph.graph import END\nx: END',
])
def test_text_cannot_be_used_as_a_type(code):
    assert find(code)


def test_ordinary_annotations_are_allowed():
    code = (
        "from typing import Annotated, Literal, Optional, TypedDict\n"
        "from operator import add\nfrom pydantic import BaseModel, Field\n"
        "class Lab(BaseModel):\n    kind: Literal['a', 'b']\n    name: str = Field(description='n')\n"
        "class State(TypedDict):\n    log: Annotated[list, add]\n    lab: Optional[Lab]\n    n: int | None\n"
        "def step(state: State) -> dict[str, list[str]]:\n    return {}\n"
    )
    assert find(code) == []
