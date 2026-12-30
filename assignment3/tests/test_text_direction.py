import pytest
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Inches

from deck_machine import settings
from deck_machine.text_direction import write_code, write_hebrew


def new_paragraph():
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(5), Inches(1))
    return box.text_frame.paragraphs[0]


def test_hebrew_is_right_to_left_and_english_phrases_are_their_own_runs():
    paragraph = new_paragraph()
    text = "משתמשים ב־create_deep_agent(...) וגם (ב־invoke) עם Python 3.12."
    write_hebrew(paragraph, text, size=20)
    assert paragraph.text == text
    assert paragraph._p.pPr.get("rtl") == "1"
    english = [run.text for run in paragraph.runs if run._r.rPr.get("lang") == "en-US"]
    assert english == ["create_deep_agent(...)", "invoke", "Python 3.12"]
    assert all(run._r.rPr.find(qn("a:cs")).get("typeface") == settings.TEXT_FONT for run in paragraph.runs)


def test_code_is_left_to_right_in_the_code_font():
    paragraph = new_paragraph()
    write_code(paragraph, "    return 1", size=16, color=settings.CODE_TEXT_COLOR)
    assert paragraph.text == "    return 1"
    assert paragraph._p.pPr.get("rtl") == "0"
    assert paragraph.runs[0].font.name == settings.CODE_FONT


@pytest.mark.parametrize(
    "phrase",
    [
        'f(g("x"))', "list[dict[str, int]]", "/skills/four-levels/SKILL.md", "Python 3.12+", "-5",
        "x < 10 and y >= 2", 'invoke({"messages": []})', "create_agent(model, tools=[find_labs])",
    ],
)
def test_a_left_to_right_phrase_stays_in_one_english_run(phrase):
    """PowerPoint scrambles the phrase when its brackets or signs fall into a Hebrew run."""
    paragraph = new_paragraph()
    write_hebrew(paragraph, f"הביטוי {phrase} מופיע כאן", size=20)
    english = [run.text for run in paragraph.runs if run._r.rPr.get("lang") == "en-US"]
    assert english == [phrase]


def test_hebrew_inside_code_is_a_hebrew_run():
    paragraph = new_paragraph()
    write_code(paragraph, "# הערה (כאן)", size=16, color=settings.CODE_TEXT_COLOR)
    assert paragraph.text == "# הערה (כאן)"
    hebrew = [run.text for run in paragraph.runs if run._r.rPr.get("lang") == "he-IL"]
    assert hebrew == ["הערה (כאן)"]


@pytest.mark.parametrize(
    ("text", "wrongly_joined"),
    [
        ("התשובה = 5 נקודות", "= 5"),
        ("State (מצב) -> Node (צומת)", "-> Node"),
        ("Skill / כלי", "Skill /"),
        ("x = ערך התחלתי", "x ="),
        ("עד 3 (max)", "3 (max)"),
        ("סוף: 100% (done)", "100% (done)"),
        ("שלב 1: Python", "1: Python"),
        ("הטווח (3-5) (Agent) כאן", "(3-5) (Agent)"),
        ("f(1)  # שלום", "f(1)  #"),
        ("רמה 4 - Deep Agent", "4 - Deep Agent"),
        ("רמה 3 – create_agent", "3 – create_agent"),
        ("רמה 2 · LangGraph", "2 · LangGraph"),
        ("2 · LangGraph", "2 · LangGraph"),
        ("3 · create_agent", "3 · create_agent"),
    ],
)
def test_separate_parts_of_a_hebrew_sentence_keep_their_order(text, wrongly_joined):
    """One English run reverses the order of its parts for a reader who reads from the right."""
    paragraph = new_paragraph()
    write_hebrew(paragraph, text, size=20)
    english = [run.text for run in paragraph.runs if run._r.rPr.get("lang") == "en-US"]
    assert not any(wrongly_joined in run for run in english), english


@pytest.mark.parametrize("phrase", ['print("(")', 's.split("]")'])
def test_a_bracket_inside_a_quoted_text_does_not_split_the_code(phrase):
    paragraph = new_paragraph()
    write_hebrew(paragraph, f"הקוד {phrase} מופיע כאן", size=20)
    assert [run.text for run in paragraph.runs if run._r.rPr.get("lang") == "en-US"] == [phrase]


@pytest.mark.parametrize(
    ("sentence", "english"),
    [
        ('קוד f(g("x")) כאן', ['f(g("x"))']),
        ("הטיפוס list[dict[str, int]] מתאר", ["list[dict[str, int]]"]),
        ("ב־/skills/four-levels/SKILL.md בלבד", ["/skills/four-levels/SKILL.md"]),
        ("התנאי x < 10 and y >= 2 נכון", ["x < 10 and y >= 2"]),
        ("וגם x = 5 * (2 + 3).", ["x = 5 * (2 + 3)"]),
        ("ערך -5 ועלות $5 בשפת C++ עם Python 3.12+", ["-5", "$5", "C++", "Python 3.12+"]),
        ("C++ ו־-5 וגם ב-5 צעדים", ["C++", "-5", "5"]),
        ('קריאה invoke({"messages": []}) ואז (Agent) מוכן?', ['invoke({"messages": []})', "Agent"]),
        ("כאן create_agent(model, tools=[find_labs])", ["create_agent(model, tools=[find_labs])"]),
        ("צריך (3-5 צעדים) ו־100% כיסוי, ראו .env.", ["3-5", "100%", ".env"]),
        ("נתיב ['/skills/'] עם @tool ו־#תגית: Lab 4 - Deep Agents", ["['/skills/']", "@tool", "Lab 4 - Deep Agents"]),
        ('Skills נטענים מתוך ["/skills/"] לפי הצורך', ["Skills", '["/skills/"]']),
        ("עלות: 100% מהקוד ב-Python 3.12?", ["100%", "Python 3.12"]),
        ("(1) בניית גרף; (2) הרצה [ב־invoke].", ["1", "2", "invoke"]),
        ("Lab 1 - אבני בניין", ["Lab 1"]),
        ("API: create_agent, MemorySaver", ["API: create_agent, MemorySaver"]),
        ("create_deep_agent(...) מחזיר סוכן (graph) מוכן", ["create_deep_agent(...)", "graph"]),
        ("התשובה = 5 נקודות", ["5"]),
        ("State (מצב) -> Node (צומת)", ["State", "Node"]),
        ("Skill / כלי", ["Skill"]),
        ("x = ערך התחלתי", ["x"]),
        ("עד 3 (max)", ["3", "max"]),
        ("סוף: 100% (done)", ["100%", "done"]),
        ("שלב 1: Python", ["1", "Python"]),
        ("הטווח (3-5) (Agent) כאן", ["3-5", "Agent"]),
        ("f(1)  # שלום", ["f(1)"]),
        ('הקוד print("(") מופיע', ['print("(")']),
        ('הקוד s.split("]") מופיע', ['s.split("]")']),
        ('המילה דו"ח על Python', ["Python"]),
    ],
)
def test_the_english_parts_of_a_hebrew_sentence(sentence, english):
    paragraph = new_paragraph()
    write_hebrew(paragraph, sentence, size=20)
    assert paragraph.text == sentence
    assert [run.text for run in paragraph.runs if run._r.rPr.get("lang") == "en-US"] == english


@pytest.mark.parametrize(
    ("line", "hebrew"),
    [
        ("# הערה (כאן)", ["הערה (כאן)"]),
        ('print("שלום (עולם)")', ["שלום (עולם)"]),
        ('name = "קורס Python"  # שם הקורס.', ["קורס", "שם הקורס."]),
        ('x = "דו"ח"', ['דו"ח']),
    ],
)
def test_the_hebrew_parts_of_a_code_line(line, hebrew):
    paragraph = new_paragraph()
    write_code(paragraph, line, size=16, color=settings.CODE_TEXT_COLOR)
    assert paragraph.text == line
    assert [run.text for run in paragraph.runs if run._r.rPr.get("lang") == "he-IL"] == hebrew
