import pytest

from deck_machine.faked_output import find_faked_prints

EXPECTED = "study_guide.md\n# Labs\n- lab2: LangGraph"


@pytest.mark.parametrize(
    "code",
    [
        'print("study_guide.md")',
        'print("# Labs\\n- lab2: LangGraph")',
        'print("- lab2:", "LangGraph")',
        'print(f"- lab2: LangGraph")',
        'name = "LangGraph"\nprint(f"- lab2: {name}")',
        'heading = "# Labs"\nprint(heading)',
        'print("- lab2: " + "LangGraph", end="")',
    ],
)
def test_printing_fixed_text_of_the_expected_result_is_reported(code):
    [problem] = find_faked_prints(code, EXPECTED)
    assert problem.startswith("delete this line from code: print(")
    assert "show what the agent or the code really produced" in problem


@pytest.mark.parametrize(
    "code",
    [
        'print("Labs:", result["files"])',
        'print(f"- lab2: {topic}")',
        'name = "lab2"\nname = find(name)\nprint(name)',
        'for name in ["lab2"]:\n    print(name)',
        'heading = "# Labs"\ndef show(heading):\n    print(heading)',
        'print("Answer from the model")',
        'print(content)',
        'print()',
        'print("")',
        'broken(',
    ],
)
def test_a_print_with_a_computed_value_or_other_text_is_allowed(code):
    assert find_faked_prints(code, EXPECTED) == []


def test_each_faked_line_is_reported_on_its_own():
    problems = find_faked_prints('print("# Labs")\nprint(\n    "- lab2: LangGraph"\n)', EXPECTED)
    assert len(problems) == 2
    assert 'print( "- lab2: LangGraph" )' in problems[1]
