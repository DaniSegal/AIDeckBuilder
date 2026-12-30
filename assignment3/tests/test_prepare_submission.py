import json
import os
import shutil
from pathlib import Path

import pytest
from conftest import SKILL_FILE, TEST_DATA
from pptx import Presentation

from deck_machine import powerpoint_builder, settings
from deck_machine.file_hashes import hash_file
from deck_machine.pdf_export import PowerPointMissingError, export_pdf
from deck_machine.powerpoint_builder import build_deck
from deck_machine.submission import prepare_submission

FIRST_RUN, SECOND_RUN, FAILED_RUN = "run_20260101_000001", "run_20260101_000002", "run_20260101_000003"
SKILL = settings.SKILL_PATH.lstrip("/")


def save_json(file_path: Path, content: dict):
    file_path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")


def change_report(run_folder: Path, **changes):
    report_file = run_folder / "final_report.json"
    save_json(report_file, json.loads(report_file.read_text(encoding="utf-8")) | changes)


def name_round(run_folder: Path, status: str = "success"):
    name = run_folder.name
    report = {"status": status, "deck": f"output/{name}/round_1/deck.pptx"}
    save_json(run_folder / "round_1" / "report.json", report)


def make_project(project: Path):
    """A workspace with one run that passed and one that failed. Built once, then copied."""
    workspace = project / "workspace"
    (workspace / SKILL).parent.mkdir(parents=True)
    for name in settings.RUN_INPUT_FILE_NAMES:
        shutil.copy(settings.WORKSPACE_FOLDER / name, workspace)
    shutil.copy(SKILL_FILE, workspace / SKILL)
    shutil.copy(TEST_DATA / "full_test_outline.json", workspace / "outline.json")
    run_folder = workspace / "output" / FIRST_RUN
    (run_folder / "round_1").mkdir(parents=True)
    result = build_deck("outline.json", "deck.pptx", workspace, run_folder / "round_1")
    assert result.status == "success", result.problems
    name_round(run_folder)
    save_json(run_folder / "final_report.json", {
        "status": "success",
        "skill_proof": {"skill_sha256": hash_file(workspace / SKILL)},
        "input_sha256": {name: hash_file(workspace / name) for name in settings.RUN_INPUT_FILE_NAMES},
    })
    (run_folder / "log.jsonl").write_text('{"event": "run_started"}\n', encoding="utf-8")
    add_run(project, FAILED_RUN, "failed")


def add_run(project: Path, name: str, status: str = "success"):
    output = project / "workspace" / "output"
    shutil.copytree(output / FIRST_RUN, output / name)
    name_round(output / name, status)
    change_report(output / name, status=status)


@pytest.fixture(scope="module")
def built_project(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("built_project")
    make_project(folder)
    return folder


@pytest.fixture
def project(built_project, tmp_path) -> Path:
    return Path(shutil.copytree(built_project, tmp_path / "project"))


@pytest.fixture(autouse=True)
def skip_the_examples(monkeypatch):
    """Running the measured code is slow and has tests of its own. One test here still runs it."""
    monkeypatch.setattr(powerpoint_builder, "check_examples", lambda outline, numbers: [])


def export_fake_pdf(deck_file: Path, pdf_file: Path, pages: int | None = None):
    pages = len(Presentation(deck_file).slides) if pages is None else pages
    pdf_file.write_bytes(b"%PDF-1.7\n<</Type/Pages>>\n" + b"<</Type/Page>>\n" * pages)


def list_result(project: Path) -> dict[str, bytes]:
    files = [path for folder in ("final", "evidence") for path in (project / folder).rglob("*")]
    files.append(project / "workspace/outline.json")
    return {path.relative_to(project).as_posix(): path.read_bytes() for path in files if path.is_file()}


def assert_refused(project: Path, reason: str, run_name: str = FIRST_RUN, export=export_fake_pdf):
    before = list_result(project)
    with pytest.raises(ValueError, match=reason) as refusal:
        prepare_submission(run_name, project, export)
    assert list_result(project) == before
    return str(refusal.value)


def test_a_successful_run_is_packed_with_the_failed_runs_beside_it(project, monkeypatch):
    monkeypatch.undo()
    submission = prepare_submission(FIRST_RUN, project, export_fake_pdf)
    run_folder = project / "workspace" / "output" / FIRST_RUN
    assert submission.pdf_missing_reason is None and submission.slide_count == 22
    assert (project / "final/deck.pptx").read_bytes() == (run_folder / "round_1/deck.pptx").read_bytes()
    assert (project / "final/deck.pdf").is_file()
    for name in ("log.jsonl", "final_report.json", "round_1/report.json", "round_1/outline.json"):
        assert (project / "evidence/final_run" / name).read_bytes() == (run_folder / name).read_bytes()
        assert (project / "evidence/earlier_runs" / FAILED_RUN / name).is_file()
    assert not list((project / "evidence").rglob("*.pptx"))
    assert not list(project.glob(".packing_*"))


def test_packing_another_run_replaces_the_result_and_keeps_other_files(project):
    prepare_submission(FIRST_RUN, project, export_fake_pdf)
    own_file = project / "evidence/final_run/notes.txt"
    own_file.write_text("mine", encoding="utf-8")
    add_run(project, SECOND_RUN)
    prepare_submission(SECOND_RUN, project, export_fake_pdf)
    assert SECOND_RUN in (project / "evidence/final_run/round_1/report.json").read_text(encoding="utf-8")
    assert (project / "evidence/earlier_runs" / FIRST_RUN / "log.jsonl").is_file()
    assert not (project / "evidence/earlier_runs" / SECOND_RUN).exists()
    assert own_file.read_text(encoding="utf-8") == "mine"


def test_runs_that_are_no_longer_on_this_computer_keep_their_evidence(project):
    prepare_submission(FIRST_RUN, project, export_fake_pdf)
    add_run(project, SECOND_RUN)
    for name in (FIRST_RUN, FAILED_RUN):
        shutil.rmtree(project / "workspace/output" / name)
    prepare_submission(SECOND_RUN, project, export_fake_pdf)
    for name in (FIRST_RUN, FAILED_RUN):
        assert (project / "evidence/earlier_runs" / name / "round_1/outline.json").is_file()


def test_a_file_that_is_in_use_stops_the_packing_before_any_change(project, monkeypatch):
    prepare_submission(FIRST_RUN, project, export_fake_pdf)
    add_run(project, SECOND_RUN)
    before = list_result(project)
    replace = os.replace

    def refuse_the_open_pdf(source, target):
        if Path(source) == project / "final/deck.pdf":
            raise PermissionError(13, "in use")
        replace(source, target)

    monkeypatch.setattr(os, "replace", refuse_the_open_pdf)
    with pytest.raises(PermissionError):
        prepare_submission(SECOND_RUN, project, export_fake_pdf)
    assert list_result(project) == before


def test_a_copy_that_fails_puts_the_old_result_back(project, monkeypatch):
    prepare_submission(FIRST_RUN, project, export_fake_pdf)
    add_run(project, SECOND_RUN)
    before = list_result(project)
    copy_tree = shutil.copytree

    def copy_half_and_fail(source, target, **options):
        # copytree calls itself by its name, so the real one is put back first.
        monkeypatch.setattr(shutil, "copytree", copy_tree)
        copy_tree(source, target, **options)
        raise OSError(28, "no space left")

    monkeypatch.setattr(shutil, "copytree", copy_half_and_fail)
    with pytest.raises(OSError, match="no space"):
        prepare_submission(SECOND_RUN, project, export_fake_pdf)
    assert list_result(project) == before


@pytest.mark.parametrize(("name", "reason"), [
    (FAILED_RUN, "did not succeed"),
    ("run_20990101_000000", "There is no run"),
    ("../" + FIRST_RUN, "name of a run folder only"),
])
def test_a_run_that_cannot_be_submitted_changes_nothing(project, name, reason):
    assert_refused(project, reason, name)


@pytest.mark.parametrize("name", [SKILL, *settings.RUN_INPUT_FILE_NAMES])
def test_a_run_made_from_another_file_is_refused(project, name):
    file_path = project / "workspace" / name
    file_path.write_bytes(file_path.read_bytes() + b" \n")
    assert_refused(project, f"different {Path(name).name}")


def test_other_line_endings_are_not_a_different_file(project):
    for name in (SKILL, *settings.RUN_INPUT_FILE_NAMES):
        file_path = project / "workspace" / name
        content = file_path.read_bytes().replace(b"\r\n", b"\n")
        file_path.write_bytes(content.replace(b"\n", b"\r\n"))
    prepare_submission(FIRST_RUN, project, export_fake_pdf)


def test_a_run_without_recorded_hashes_is_refused_with_the_reason(project):
    change_report(project / "workspace/output" / FIRST_RUN, input_sha256=None)
    assert_refused(project, "made before the hashes of brief.json")


# The fake values are put together here, so that the scan of the tests does not find them.
@pytest.mark.parametrize("secret", [
    "C:" + "\\\\Users\\\\nobodyreal\\\\deck.pptx",
    "/home" + "/nobodyreal/deck.pptx",
    "sk-" + "proj-abcdefghijklmnop1234",
    "nobodyreal" + "@example.org",
])
def test_private_content_in_the_evidence_is_refused_without_showing_it(project, secret):
    log_file = project / "workspace/output" / FAILED_RUN / "log.jsonl"
    log_file.write_text(f'{{"note": "{secret}"}}', encoding="utf-8")
    message = assert_refused(project, f"earlier_runs/{FAILED_RUN}/log.jsonl holds")
    assert "nobodyreal" not in message and "abcdefgh" not in message


@pytest.mark.parametrize("name", ["README.md", "changes.md", "deck_machine/a.py", "tests/a.py"])
def test_private_content_in_a_published_file_is_refused(project, name):
    (project / name).parent.mkdir(exist_ok=True)
    (project / name).write_text("ghp_" + "a" * 36, encoding="utf-8")
    assert_refused(project, f"{name} holds something that looks like a secret key")


def test_an_env_file_is_never_read(project):
    (project / ".env").write_text("ghp_" + "a" * 36, encoding="utf-8")
    prepare_submission(FIRST_RUN, project, export_fake_pdf)


def test_an_outline_that_does_not_rebuild_the_deck_is_refused(project):
    outline_file = project / "workspace/output" / FIRST_RUN / "round_1/outline.json"
    outline = json.loads(outline_file.read_text(encoding="utf-8"))
    outline["slides"][1]["speaker_notes"] += " ועוד משפט"
    save_json(outline_file, outline)
    assert_refused(project, "the speaker notes in the file do not match")


def recolor_a_title(presentation):
    presentation.slides[1].shapes.title.text_frame.paragraphs[0].runs[0].font.italic = True


def move_a_shape(presentation):
    presentation.slides[1].shapes[0].left += 1000


@pytest.mark.parametrize("edit", [recolor_a_title, move_a_shape])
def test_a_deck_whose_look_was_changed_by_hand_is_refused(project, edit):
    deck = project / "workspace/output" / FIRST_RUN / "round_1/deck.pptx"
    presentation = Presentation(deck)
    edit(presentation)
    presentation.save(deck)
    assert_refused(project, "ppt/slides/slide2.xml of the deck differs")


def test_the_deck_names_no_person(project):
    properties = Presentation(project / "workspace/output" / FIRST_RUN / "round_1/deck.pptx").core_properties
    assert properties.author == properties.last_modified_by == settings.DECK_AUTHOR
    assert properties.title and properties.comments == ""


@pytest.mark.parametrize(("pages", "reason"), [(3, "has 3 pages, the deck has 22"), (0, "cannot be counted")])
def test_a_pdf_without_one_page_for_every_slide_is_refused(project, pages, reason):
    assert_refused(project, reason, export=lambda deck, pdf: export_fake_pdf(deck, pdf, pages))


def test_without_powerpoint_the_rest_is_packed_and_a_hand_made_pdf_is_kept(project):
    def have_no_powerpoint(deck, pdf):
        raise PowerPointMissingError("Microsoft PowerPoint is not installed")

    submission = prepare_submission(FIRST_RUN, project, have_no_powerpoint)
    assert "not installed" in submission.pdf_missing_reason
    assert not (project / "final/deck.pdf").exists()
    export_fake_pdf(project / "final/deck.pptx", project / "final/deck.pdf")
    assert prepare_submission(FIRST_RUN, project, have_no_powerpoint).pdf_missing_reason is None
    assert (project / "final/deck.pdf").is_file()


def test_powerpoint_exports_a_pdf_with_every_page_and_no_personal_name(project):
    try:
        export_pdf(project / "workspace/output" / FIRST_RUN / "round_1/deck.pptx", project / "probe.pdf")
    except PowerPointMissingError:
        pytest.skip("Microsoft PowerPoint is not installed")
    assert prepare_submission(FIRST_RUN, project).pdf_missing_reason is None
    assert f"/Author({settings.DECK_AUTHOR})".encode() in (project / "final/deck.pdf").read_bytes()
