"""The Skill says what each code slide holds. Code written that way must pass the rules of a code slide."""

from deck_machine import settings
from deck_machine.example_runner import check_examples
from deck_machine.outline_checks import check_slides
from deck_machine.scenario_checks import Scenario, check_scenario, read_scenario
from deck_machine.slide_format import Outline

LEVEL_1 = '''from langchain.tools import tool

LAB_CATALOG = {
    "lab1": "building blocks", "lab2": "LangGraph",
    "lab3": "create_agent", "lab4": "Deep Agents",
}

@tool
def find_lab(lab_id: str) -> str:
    """Return the topic of a course lab."""
    return LAB_CATALOG.get(lab_id, "unknown")

print(find_lab.invoke({"lab_id": lab_id}))'''

LEVEL_1_WITH_MODEL = '''from langchain.messages import HumanMessage
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="gpt-5.4-mini")
model = llm.bind_tools([find_lab])
reply = model.invoke([HumanMessage(question)])
for call in reply.tool_calls:
    print(call["name"], call["args"])'''

LEVEL_2 = '''from typing import TypedDict
from langgraph.graph import StateGraph, START, END
class State(TypedDict):
    lab_id: str
    topic: str

def find(state: State) -> dict:
    return {"topic": find_lab.invoke(state["lab_id"])}

def route(state: State) -> str:
    return "find" if state["lab_id"] in LAB_CATALOG else END

builder = StateGraph(State).add_node("find", find)
builder.add_conditional_edges(START, route)
builder.add_edge("find", END)
print(builder.compile().invoke({"lab_id": lab_id})["topic"])'''

LEVEL_3 = '''from langchain.agents import create_agent

agent = create_agent(
    model="openai:gpt-5.4-mini",
    tools=[find_lab],
    system_prompt="Answer from the lab catalog.",
)
message = {"role": "user", "content": question}
result = agent.invoke({"messages": [message]})
print(result["messages"][-1].content)'''

LEVEL_4 = '''from deepagents import create_deep_agent

agent = create_deep_agent(
    model="openai:gpt-5.4-mini",
    tools=[find_lab],
    system_prompt="Cover lab1 to lab4. Use find_lab.",
)
message = {"role": "user", "content": task}
result = agent.invoke({"messages": [message]})
for path, file in result["files"].items():
    print(path)
    print(file["content"])'''


def make_slide(slide_id: str, level: int, code: str, kind: str, depends_on, code_input: str, expected: str) -> dict:
    return {
        "id": slide_id, "type": "code", "level": level, "title": "דוגמה", "code": code,
        "code_origin": "new", "depends_on": depends_on, "code_input": code_input,
        "expected_result": expected, "result_kind": kind, "source_ids": ["lab1"],
        "speaker_notes": " ".join(["מילה"] * 25),
    }


def test_the_recipe_of_every_level_fits_the_limits_and_the_measured_ones_run():
    outline = Outline.model_validate({"slides": [
        make_slide("l1_code", 1, LEVEL_1, "measured", None, 'lab_id = "lab2"', "LangGraph"),
        make_slide("l1_model", 1, LEVEL_1_WITH_MODEL, "illustration", "l1_code",
                   'question = "What is lab2 about?"', "find_lab {'lab_id': 'lab2'}"),
        make_slide("l2_code", 2, LEVEL_2, "measured", "l1_code", 'lab_id = "lab2"', "LangGraph"),
        make_slide("l3_code", 3, LEVEL_3, "illustration", "l1_code",
                   'question = "What is lab2 about?"', "lab2: LangGraph"),
        make_slide("l4_code", 4, LEVEL_4, "illustration", "l1_code",
                   'task = "Write study_guide.md"',
                   "/study_guide.md\n- lab1: building blocks\n- lab2: LangGraph\n- lab3\n- lab4"),
    ]})
    scenario = read_scenario(settings.WORKSPACE_FOLDER / settings.BRIEF_FILE_NAME)
    assert scenario == Scenario("find_lab", "study_guide.md", "LAB_CATALOG", ("lab1", "lab2", "lab3", "lab4"))
    assert check_slides(outline, {"lab1"}) == []
    assert check_scenario(outline, list(range(1, 6)), scenario) == []
    assert check_examples(outline) == []
