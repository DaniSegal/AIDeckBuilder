import json

from conftest import SKILL_FILE

from deck_machine.skill_proof import SkillReading, check_skill_proof


def make_reading(tmp_path) -> SkillReading:
    file = tmp_path / "SKILL.md"
    file.write_text("one\ntwo\n\nfour\n", encoding="utf-8")
    return SkillReading(file)


def test_the_file_is_complete_only_when_every_line_was_shown(tmp_path):
    reading = make_reading(tmp_path)
    reading.note_shown_text("     1\tone\n     2\ttwo")
    assert not reading.is_complete and "line 3 was not read" in reading.describe_missing()
    reading.note_shown_text("     3\t\n     4\tfour")
    assert reading.is_complete


def test_numbers_inside_the_text_do_not_count(tmp_path):
    reading = make_reading(tmp_path)
    reading.note_shown_text("     1\tsee line 2\t3\t4\n   1.1\trest of line 1")
    assert not reading.is_complete


def test_the_rule_is_checked_on_the_last_slide_of_each_level(tmp_path, full_outline):
    last = [s for s in full_outline["slides"] if s.get("level") == 2][-1]
    last["title"] = "מתי בוחרים בתזמור"
    file = tmp_path / "outline.json"
    file.write_text(json.dumps(full_outline), encoding="utf-8")
    proof = check_skill_proof(file, SkillReading(SKILL_FILE))
    assert proof["levels_following_the_rule"] == [2] and not proof["followed"]


def test_a_missing_outline_does_not_follow_the_rule(tmp_path):
    assert not check_skill_proof(tmp_path / "outline.json", SkillReading(SKILL_FILE))["followed"]
