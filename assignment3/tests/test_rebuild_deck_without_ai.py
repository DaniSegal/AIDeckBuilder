import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "rebuild_deck_without_ai.py"


def test_the_command_fails_clearly_for_an_outline_outside_the_workspace(tmp_path):
    outside = tmp_path / "outline.json"
    outside.write_text("{}", encoding="utf-8")
    run = subprocess.run([sys.executable, SCRIPT, outside], capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 1
    assert "Status: failed" in run.stdout and "outside the workspace" in run.stdout
    assert "Traceback" not in run.stderr
