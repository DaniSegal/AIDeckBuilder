from types import SimpleNamespace

import create_deck_with_ai
from deck_machine import settings


def test_a_missing_key_gives_a_clear_message(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(create_deck_with_ai, "create_model", lambda: 1 / 0)
    assert create_deck_with_ai.main(tmp_path / "no.env") == 1
    assert "OPENAI_API_KEY is missing" in capsys.readouterr().out


def test_a_failed_run_prints_its_problems_and_returns_1(tmp_path, capsys, monkeypatch):
    outcome = SimpleNamespace(
        status="failed", stop_reason=None, deck_path=None, problems=["Slide 2 ('goals'): too long"], warnings=[],
        folder=settings.WORKSPACE_FOLDER.resolve() / "output" / "run_x",
    )
    monkeypatch.setenv("OPENAI_API_KEY", "test-value-not-a-key")
    monkeypatch.setattr(create_deck_with_ai, "create_model", lambda: None)
    monkeypatch.setattr(create_deck_with_ai, "create_deck", lambda model: outcome)
    assert create_deck_with_ai.main(tmp_path / "no.env") == 1
    printed = capsys.readouterr().out
    assert "Status:  failed" in printed and "Slide 2" in printed and "output/run_x" in printed
