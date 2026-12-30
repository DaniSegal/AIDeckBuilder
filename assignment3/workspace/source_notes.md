# Source notes

Facts in our own words, one section per source id. Checked against the course labs and the installed
libraries (langchain 1.3.4, langgraph 1.2.4, deepagents 0.6.8). Course code: Ed Donner, 2025, MIT licence.
Code here is a pattern, not slide content. Do not state anything about these APIs that is not here.

## The four levels (lab1)

Each level is built on the ones before it:
1. Building blocks: `langchain-core` and `langchain-openai`
2. Orchestration: `langgraph`
3. Agent: `langchain` (`create_agent`)
4. Harness: `deepagents` (`create_deep_agent`)

A higher level gives more convenience and less control. It is not a promise of better quality and it is
not required: pick the lowest level that does the job comfortably.

## What each level saves (lab1 to lab4 and their documentation)

Everything said about saving, responsibility and choosing must agree with this table.

| Level | Saved | Stays with the developer | Do not use when | Fits |
|---|---|---|---|---|
| 1 building blocks | one model interface; tool schemas built from the function | the tool loop, conversation history, stopping, errors, memory | several tools and turns: a hand-written loop grows quickly | one model call, extraction, classification, a flow controlled line by line |
| 2 LangGraph | running the steps, routing, passing and merging state; with a checkpointer also saving it between calls, and replay | the design of nodes, edges and routing, the state schema, the model calls | a single straight call: too much code and too many concepts | branches, loops, several steps with strict rules, resumable work |
| 3 create_agent | the model-and-tools loop, message handling, graph wiring | good tools and descriptions, the prompt, permissions, limits, checking the answer | an unusual control flow: the loop has a fixed shape | an assistant that picks among a few tools |
| 4 create_deep_agent | planning, a working filesystem, delegation to sub-agents, loading of skills | the intent, custom tools and their safety, permissions, limits, checking the results | a short question: more model calls, cost and time | long tasks with many steps that produce files |

## lab1 and docs_tools: level 1, building blocks

- Gives: chat models (`ChatOpenAI`), messages (`SystemMessage`, `HumanMessage`, `AIMessage`,
  `ToolMessage`), the `@tool` decorator, structured output, streaming.
- `model.invoke(...)` returns an `AIMessage`; its text is in `.content`.
- `@tool` turns a function into a tool: the name, the docstring (description) and the type hints
  (argument schema) are what the model sees. `tool.invoke({...})` runs it directly, with no model.
- `tool.invoke(call)`, with a whole entry of `.tool_calls`, returns the `ToolMessage` itself.
- `model.bind_tools([...])` lets the model ask for a tool. The request appears in `.tool_calls`
  (name, args, id). The model never runs the tool; your code runs it and returns a `ToolMessage` with
  the same `tool_call_id`, then calls the model again.
- `model.with_structured_output(PydanticClass)` returns an object of that class.

```python
from langchain.messages import HumanMessage
from langchain.tools import tool
from langchain_openai import ChatOpenAI

@tool
def get_price(symbol: str) -> float:
    """Return the share price of a ticker symbol."""
    return {"AAPL": 241.5}.get(symbol, 0.0)

llm = ChatOpenAI(model="gpt-5.4-mini")
model = llm.bind_tools([get_price])
messages = [HumanMessage("Price of AAPL?")]
messages.append(model.invoke(messages))
for call in messages[-1].tool_calls:
    messages.append(get_price.invoke(call))
print(model.invoke(messages).content)
```

The shared scenario with a model, on a slide with `depends_on`: `find_lab` and `question` come from
the earlier code slide and the input. It is a shape to follow, not slide content.

```python
from langchain.messages import HumanMessage
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="gpt-5.4-mini")
model = llm.bind_tools([find_lab])
reply = model.invoke([HumanMessage(question)])
for call in reply.tool_calls:
    print(call["name"], call["args"])
```

## lab2 and docs_graph_api: level 2, orchestration with LangGraph

- A graph of nodes (plain Python functions) joined by edges. A shared state moves between them.
- State is usually a `TypedDict`. A node returns only the fields it updates. By default a new value
  replaces the old one; a reducer such as `Annotated[list, add_messages]` appends instead.
- Five steps: define State, `StateGraph(State)`, `add_node`, `add_edge` (from `START`, to `END`),
  `compile`. Then `graph.invoke(initial_state)` returns the final state.
- Routing: `add_conditional_edges(node, function_returning_next_node)`. For tools, lab2 uses the
  prebuilt `ToolNode` and `tools_condition` from `langgraph.prebuilt`.
- A model is optional: a graph works with plain functions only.
- Memory: `compile(checkpointer=InMemorySaver())` plus
  `config={"configurable": {"thread_id": "1"}}` keeps state between calls. `MemorySaver` is the same
  class under its older name. A SQLite checkpointer survives restarts.

```python
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class State(TypedDict):
    number: int

def double(state: State) -> dict:
    return {"number": state["number"] * 2}

builder = StateGraph(State)
builder.add_node("double", double)
builder.add_edge(START, "double")
builder.add_edge("double", END)
print(builder.compile().invoke({"number": 2})["number"])
```

A conditional edge: a routing function returns the name of the next node, or `END`.

```python
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class State(TypedDict):
    number: int

def grow(state: State) -> dict:
    return {"number": state["number"] + 1}

def choose(state: State) -> str:
    return "grow" if state["number"] < 3 else END

builder = StateGraph(State).add_node("grow", grow)
builder.add_edge(START, "grow")
builder.add_conditional_edges("grow", choose)
print(builder.compile().invoke({"number": 0})["number"])
```

The shared scenario at level 2, on a slide with `depends_on`: `find_lab` and `lab_id` come from
the earlier code slide. It is a shape to follow, not slide content.

It routes: a known lab goes to the node, an unknown one ends the graph at once.

```python
from typing import TypedDict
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
print(builder.compile().invoke({"lab_id": lab_id})["topic"])
```

Without a checkpointer nothing is kept between calls: every `invoke` starts from its input only.

Short memory: with a checkpointer, the same `thread_id` continues the saved state. A field with a
reducer keeps growing.

```python
from operator import add
from typing import Annotated, TypedDict
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START

class State(TypedDict):
    seen: Annotated[list, add]

builder = StateGraph(State)
builder.add_node("keep", lambda state: {"seen": []})
builder.add_edge(START, "keep")
graph = builder.compile(checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "1"}}
graph.invoke({"seen": ["lab1"]}, config)
print(graph.invoke({"seen": ["lab2"]}, config)["seen"])
```

## lab3 and docs_agents: level 3, create_agent

- `create_agent(model, tools=[...], system_prompt=...)` from `langchain.agents` builds the ready
  model-and-tools loop. The result is a compiled LangGraph graph.
- `model` may be a string such as `"openai:gpt-5.4-mini"`.
- Call: `agent.invoke({"messages": [{"role": "user", "content": "..."}]})`; the answer is
  `result["messages"][-1].content`.
- The loop: the model answers or asks for tools; the tools run; results return to the model; it ends
  when the model asks for no more tools.
- Memory: `checkpointer=InMemorySaver()` and a `thread_id` in the config.
- `response_format=PydanticClass` puts a typed object in `result["structured_response"]`.
- Middleware shapes the loop: `@wrap_tool_call`, `ModelCallLimitMiddleware`,
  `SummarizationMiddleware`, `HumanInTheLoopMiddleware`, from `langchain.agents.middleware`.
- When middleware runs: `before_agent` once when a call starts; `before_model` before every model
  call; `wrap_model_call` around it; `after_model` after every model reply; `wrap_tool_call` around
  every tool run; `after_agent` once at the end.
- The most common choice.

```python
from langchain.agents import create_agent
from langchain.tools import tool

@tool
def get_weather(city: str) -> str:
    """Return today's weather in a city."""
    return "sunny"

agent = create_agent(
    model="openai:gpt-5.4-mini",
    tools=[get_weather],
    system_prompt="Answer briefly.",
)
message = {"role": "user", "content": "Weather in Rome?"}
result = agent.invoke({"messages": [message]})
print(result["messages"][-1].content)
```

## lab4 and docs_deep_agents: level 4, create_deep_agent

- `create_deep_agent(model=..., tools=[...], system_prompt=..., backend=..., skills=[...],
  subagents=[...])` from `deepagents` wraps the agent loop in a harness. It is also a LangGraph graph.
- Built in: a planning tool (`write_todos`), file tools (`ls`, `read_file`, `write_file`,
  `edit_file`, `glob`, `grep`) and a `task` tool that delegates to sub-agents with their own context.
- A sub-agent is a dictionary with `name`, `description`, `system_prompt`, and optionally `tools`,
  `model`, `skills`.
- Passing `tools` adds to the built-in tools.
- The `task` tool hands a sub-task to a sub-agent that works in its own context and returns only its
  result. The agent uses it when it decides to.
- The agent knows only what it is told: a guide about all labs needs the lab ids in the request or in
  `system_prompt`, for example `"Cover lab1 to lab4. Use find_lab."`.

```python
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

folder = FilesystemBackend(
    root_dir="box", virtual_mode=True
)
agent = create_deep_agent(
    model="openai:gpt-5.4-mini",
    system_prompt="You write short reports.",
    backend=folder,
)
message = {"role": "user", "content": "Write notes.md."}
agent.invoke({"messages": [message]})
```

With the default backend no file appears on disk. The files the agent wrote are in the result, in
`result["files"]`: the key is the path with a leading `/` (`"/notes.md"`), the value is a dictionary
whose `"content"` is the text. Show the file the agent really wrote like this:

```python
from deepagents import create_deep_agent

agent = create_deep_agent(model="openai:gpt-5.4-mini")
message = {"role": "user", "content": "Write notes.md."}
result = agent.invoke({"messages": [message]})
for path, file in result["files"].items():
    print(path)
    print(file["content"])
```

## docs_skills: Agent Skills

- A skill is a folder with a `SKILL.md`: YAML front matter (`name`, `description`) and instructions.
- Only the name and description go into the system prompt. The agent reads the whole file with its
  file tool when the skill fits the task. This is called progressive disclosure.
- Given with `skills=["/skills/"]`, a path inside the backend.

## docs_backends: backends

- The backend decides where the agent's files live. The default `StateBackend` keeps them in the
  conversation state. `FilesystemBackend(root_dir=..., virtual_mode=True)` uses a real folder and
  blocks paths that leave it.
- The backend limits only the built-in file tools. A tool you write must check its own paths.

## slide_kit: building a slide in the course

- `build_slide(title, key_points, recommendation, outfile)` creates a new `Presentation`, adds one
  branded slide and saves it. A second call with the same outfile overwrites the first file.

## fleet_skill: the course's original skill

- `fleet-slide` is a house style for one recommendation slide: a short title, exactly three points,
  one recommendation. Its workflow: read, distill, call the slide tool. It covers one slide only, so
  a full deck needs a new skill and a new builder.

## docs_python_pptx: python-pptx

- A Python library that creates and reads `.pptx` files: `Presentation()`,
  `slides.add_slide(layout)`, text frames, tables, speaker notes (`slide.notes_slide`), `save(path)`.
