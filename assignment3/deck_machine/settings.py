from pathlib import Path

from pptx.dml.color import RGBColor

WORKSPACE_FOLDER = Path(__file__).resolve().parent.parent / "workspace"
OUTPUT_FOLDER_NAME = "output"
SOURCES_FILE_NAME = "sources.json"
DEFAULT_OUTLINE_FILE_NAME = "outline.json"
OUTLINE_COPY_FILE_NAME = "outline.json"
DEFAULT_DECK_FILE_NAME = "deck.pptx"
MAXIMUM_FILE_NAME_CHARACTERS = 100
LOG_FILE_NAME = "log.jsonl"
ROUND_REPORT_FILE_NAME = "report.json"
RUN_REPORT_FILE_NAME = "final_report.json"
PREVIOUS_OUTLINE_FILE_NAME = "previous_outline.json"
REPORTED_LIBRARIES = ("deepagents", "langchain", "langchain-core", "langchain-openai", "langgraph", "python-pptx", "pydantic")

BRIEF_FILE_NAME = "brief.json"
SOURCE_NOTES_FILE_NAME = "source_notes.md"
# As the agent sees them: its root folder is the workspace.
AGENT_OUTLINE_PATH = f"/{DEFAULT_OUTLINE_FILE_NAME}"
SKILLS_FOLDER = "/skills/"
SKILL_NAME = "four-levels-he-deck"
SKILL_PATH = f"{SKILLS_FOLDER}{SKILL_NAME}/SKILL.md"
# A rule that only SKILL.md states, so following it shows that the Skill was used.
SKILL_PROOF_TITLE_START = "מתי בוחרים"

# The submitted result, beside the workspace folder.
FINAL_FOLDER_NAME = "final"
FINAL_PDF_FILE_NAME = "deck.pdf"
FINAL_RUN_FOLDER = "evidence/final_run"
EARLIER_RUNS_FOLDER = "evidence/earlier_runs"
FAILURE_DEMOS_FOLDER = "evidence/failure_demos"
PDF_EXPORT_TIMEOUT_SECONDS = 180

MODEL_NAME = "gpt-5.4"
MODEL_TIMEOUT_SECONDS = 300
MODEL_MAXIMUM_RETRIES = 2
MAXIMUM_MODEL_CALLS = 40
MAXIMUM_FIX_ROUNDS = 2
# A round ends when build_deck is refused this many times in a row.
MAXIMUM_REFUSED_BUILDS = 5
MAXIMUM_PROBLEMS_SENT_TO_AGENT = 60
AGENT_TOOL_NAMES = ("write_todos", "ls", "read_file", "write_file", "edit_file", "glob", "grep", "build_deck")

EXAMPLE_TIMEOUT_SECONDS = 60
MAXIMUM_EXAMPLE_OUTPUT_CHARACTERS = 2000
# The only packages a code slide may import from. Every imported name must really exist.
CODE_SLIDE_PACKAGES = (
    "typing", "typing_extensions", "operator", "dataclasses", "pydantic",
    "langchain", "langchain_core", "langchain_openai", "langgraph", "deepagents",
)
# The only imports of code that is really run: names that reach no model, file or network.
RUNNABLE_IMPORTS = {
    "typing": {"Annotated", "Any", "Dict", "List", "Literal", "Optional", "TypedDict"},
    "typing_extensions": {"Annotated", "NotRequired", "TypedDict"},
    "operator": {"add"},
    "dataclasses": {"dataclass", "field"},
    "pydantic": {"BaseModel", "Field"},
    "langchain.tools": {"tool"},
    "langchain.messages": {"AIMessage", "HumanMessage", "SystemMessage", "ToolMessage"},
    "langchain_core.tools": {"tool"},
    "langchain_core.messages": {"AIMessage", "HumanMessage", "SystemMessage", "ToolMessage"},
    "langgraph.graph": {"END", "START", "MessagesState", "StateGraph", "add_messages"},
    "langgraph.graph.message": {"add_messages"},
    "langgraph.checkpoint.memory": {"InMemorySaver", "MemorySaver"},
}

HIGHEST_LEVEL = 4
# Levels whose code can run without a model, so each must show at least one measured example.
MEASURED_LEVELS = (1, 2)
# The building blocks the assignment names for a level: one code slide of the level must call them all.
REQUIRED_CALLS_BY_LEVEL = {1: ("ChatOpenAI", "bind_tools"), 2: ("add_conditional_edges",)}
# Mechanisms a level must explain: for each entry, a point of the level names one of the alternatives.
REQUIRED_POINT_NAMES_BY_LEVEL = {
    2: (("add_edge",), ("add_conditional_edges",)),
    3: (("ModelCallLimitMiddleware", "InMemorySaver"),),
    4: (("task",),),
}
# At these levels the name in the point must also be listed in api_names, not only a general word.
LEVELS_WITH_NAMED_API = (3,)
# Attribution addresses that may be published.
PUBLIC_EMAIL_ADDRESSES = ("noreply@anthropic.com",)
# Made-up values that the tests write, and two files that every Windows computer has. Only a whole
# match is allowed, written here with single forward slashes.
ALLOWED_FAKE_VALUES = (
    "C:/Users/somebody", "C:/Users/somebody/x", "C:/Users/somebody/file", "/Users/somebody/",
    "C:/Windows/Fonts/arial.ttf", "C:/Windows/win.ini",
)
DECK_AUTHOR = "Deck machine"
# The files a run was made from, whose hashes the run report records.
RUN_INPUT_FILE_NAMES = ("brief.json", "source_notes.md", "sources.json")
LEVEL_NAMES = {
    1: "אבני בניין",
    2: "תזמור",
    3: "סוכן",
    4: "מסגרת עבודה לסוכן",
}

RESULT_KIND_LABELS = {"measured": "נמדד בהרצה", "illustration": "להמחשה בלבד"}
CODE_ORIGIN_LABEL = "מקור הקוד"
CODE_ORIGIN_LABELS = {"source": "מהמקור", "adapted": "מותאם מהמקור", "new": "דוגמה חדשה"}
CODE_INPUT_LABEL = "קלט"
EXPECTED_RESULT_LABEL = "תוצאה צפויה"
API_NAMES_LABEL = "API"
LIMITATION_LABEL = "מגבלה"
USE_CASE_LABEL = "שימוש מתאים"

# Characters that are invisible but change how the text around them is shown.
INVISIBLE_CHARACTERS = "\u00ad\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2064\u2066-\u2069\ufeff\ufffe\uffff"

MINIMUM_SLIDES = 20
MAXIMUM_SLIDES = 24
MINIMUM_CONTENT_SLIDES_PER_LEVEL = 3
MINIMUM_NOTES_WORDS = 20
MAXIMUM_NOTES_WORDS = 60

MAXIMUM_TITLE_CHARACTERS = 40
MAXIMUM_POINTS = 5
MINIMUM_POINTS_ON_EXPLANATION_SLIDE = 3
MINIMUM_POINTS_ON_GOALS_SLIDE = 4
MINIMUM_POINTS_ON_ARCHITECTURE_SLIDE = 2
MAXIMUM_POINTS_ON_TITLE_SLIDE = 2
MAXIMUM_POINTS_ON_DIAGRAM_SLIDE = 3
MAXIMUM_POINT_CHARACTERS = 80
MAXIMUM_CALLOUT_CHARACTERS = 85
MAXIMUM_API_NAMES_CHARACTERS = 75
MAXIMUM_CODE_LINES = 16
MAXIMUM_CODE_LINE_CHARACTERS = 62
MAXIMUM_CODE_INPUT_LINES = 3
MAXIMUM_EXPECTED_RESULT_LINES = 7
MAXIMUM_SIDE_PANEL_LINE_CHARACTERS = 32
MAXIMUM_TABLE_COLUMNS = 4
MAXIMUM_TABLE_ROWS = 5
MAXIMUM_TABLE_CELL_CHARACTERS = 32
MAXIMUM_DIAGRAM_BOXES = 5
MAXIMUM_DIAGRAM_BOX_CHARACTERS = 32
MAXIMUM_SOURCES_PER_SLIDE = 6

TEXT_FONT = "Arial"
CODE_FONT = "Consolas"
TITLE_SIZE = 32
OPENING_TITLE_SIZE = 44
TEXT_SIZE = 22
SMALL_TEXT_SIZE = 18
CODE_SIZE = 16
SMALL_CODE_SIZE = 14
MINIMUM_TEXT_SIZE = 18
MINIMUM_CODE_SIZE = 14

SLIDE_WIDTH_INCHES = 13.333
SLIDE_HEIGHT_INCHES = 7.5

BACKGROUND_COLOR = RGBColor(0xF8, 0xFA, 0xFC)
TITLE_COLOR = RGBColor(0x0B, 0x2A, 0x5B)
TEXT_COLOR = RGBColor(0x1F, 0x29, 0x37)
ACCENT_COLOR = RGBColor(0x0F, 0x76, 0x6E)
PANEL_COLOR = RGBColor(0xE8, 0xEE, 0xF5)
CODE_BACKGROUND_COLOR = RGBColor(0x0F, 0x17, 0x2A)
CODE_TEXT_COLOR = RGBColor(0xF1, 0xF5, 0xF9)
WHITE_COLOR = RGBColor(0xFF, 0xFF, 0xFF)
LEVEL_COLORS = {
    1: RGBColor(0x6D, 0x28, 0xD9),
    2: RGBColor(0xB4, 0x53, 0x09),
    3: RGBColor(0x0F, 0x76, 0x6E),
    4: RGBColor(0xBE, 0x18, 0x5D),
}

# Places on the slide, in inches. A box is (left, top, width, height).
HEADING_TITLE_BOX = (4.35, 0.3, 8.4, 0.95)
HEADING_UNDERLINE_BOX = (10.45, 1.3, 2.2, 0.07)
HEADING_LEVEL_TAG_CORNER = (0.6, 0.52)
LEVEL_TAG_SIZE = (3.65, 0.5)
OPENING_TITLE_BOX = (0.8, 2.1, 11.7, 1.7)
OPENING_LEVEL_TAG_CORNER = (8.85, 1.4)
OPENING_UNDERLINE_BOX = (9.3, 4.0, 3.1, 0.09)
SUBTITLE_BOX = (0.8, 4.35, 11.7, 1.4)
SIDE_STRIPE_WIDTH = 0.35
POINTS_BOX = (0.6, 1.65, 12.15, 5.1)
CALLOUTS_BOTTOM = 6.85
CALLOUT_HEIGHT = 0.66
CALLOUT_STEP = 0.78
CALLOUT_TEXT_MARGIN = 0.3
CALLOUT_STRIPE_WIDTH = 0.12
CODE_BOX = (0.6, 1.6, 8.15, 5.0)
CODE_MARGIN = 0.15
SHORTEST_CODE_BOX = 3.0
CODE_INPUT_LABEL_BOX = (8.95, 1.55, 3.8, 0.45)
CODE_INPUT_BOX = (8.95, 2.05, 3.8, 1.3)
EXPECTED_RESULT_LABEL_BOX = (8.95, 3.55, 3.8, 0.45)
EXPECTED_RESULT_BOX = (8.95, 4.05, 3.8, 2.55)
CODE_NOTE_BOX = (4.0, 6.75, 8.75, 0.45)
SLIDE_NUMBER_BOX = (0.25, 6.95, 0.8, 0.45)
TABLE_CORNER = (0.6, 1.75)
TABLE_WIDTH = 12.15
TABLE_ROW_HEIGHT = 0.75
TABLE_BOTTOM_LIMIT = 6.9
DIAGRAM_BOXES_AREA = (0.6, 2.2, 12.15, 2.1)
DIAGRAM_ARROW_WIDTH = 0.35
DIAGRAM_ARROW_GAP = 0.08
DIAGRAM_ARROW_HEIGHT = 0.4
DIAGRAM_BOX_MARGIN = 0.05
DIAGRAM_POINTS_BOX = (0.6, 4.8, 12.15, 1.8)
SOURCES_BOX = (0.6, 1.55, 12.15, 5.3)

# PowerPoint's own margin inside a text box, on each side.
TEXT_MARGIN = 0.1
BULLET_INDENT_INCHES = 0.375
SPACE_BETWEEN_LINES_POINTS = 10
# An explanation slide with few points gets larger text and more air, when that still fits.
MOST_POINTS_FOR_LARGE_TEXT = 4
LARGE_TEXT_SIZE = 26
# The widest one that fits is used.
LARGE_SPACES_BETWEEN_LINES_POINTS = (36, 14)
# Large text must also stay this far (inches) from whatever is below it.
LARGE_TEXT_BOTTOM_GAP = 0.25
LINE_HEIGHT_PER_FONT_SIZE = 1.2


def diagram_box_width(box_count: int) -> float:
    arrow_room = DIAGRAM_ARROW_WIDTH + 2 * DIAGRAM_ARROW_GAP
    return (DIAGRAM_BOXES_AREA[2] - (box_count - 1) * arrow_room) / box_count
