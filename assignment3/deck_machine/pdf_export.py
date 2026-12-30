"""PowerPoint file in, PDF out, through the installed PowerPoint. The deck itself is not changed."""

import os
import subprocess
from pathlib import Path

from deck_machine import settings

POWERPOINT_MISSING_CODE = 3
# The paths arrive as environment variables, so no character in them can act as PowerShell code.
EXPORT_SCRIPT = f"""
$ErrorActionPreference = 'Stop'
try {{ $powerpoint = New-Object -ComObject PowerPoint.Application }} catch {{ exit {POWERPOINT_MISSING_CODE} }}
try {{
    $deck = $powerpoint.Presentations.Open($env:DECK_FILE, -1, 0, 0)
    $deck.SaveAs($env:PDF_FILE, 32)
    $deck.Close()
}} finally {{
    # PowerPoint has one instance: it is closed only when no other presentation is open in it.
    if ($powerpoint.Presentations.Count -eq 0) {{ $powerpoint.Quit() }}
}}
"""
MANUAL_WAY = "open the deck in PowerPoint, choose File > Export > Create PDF/XPS, and save it as deck.pdf"


class PowerPointMissingError(ValueError):
    pass


def export_pdf(deck_file: Path, pdf_file: Path):
    paths = {"DECK_FILE": str(deck_file.resolve()), "PDF_FILE": str(pdf_file.resolve())}
    try:
        run = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", EXPORT_SCRIPT],
            env=os.environ | paths, capture_output=True, timeout=settings.PDF_EXPORT_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        raise PowerPointMissingError("PowerShell was not found, so PowerPoint cannot be started") from None
    except subprocess.TimeoutExpired:
        raise ValueError("PowerPoint did not finish the PDF export in time") from None
    if run.returncode == POWERPOINT_MISSING_CODE:
        raise PowerPointMissingError("Microsoft PowerPoint is not installed or cannot be started")
    # PowerPoint's own error text holds full paths, so it is not repeated.
    if run.returncode != 0 or not pdf_file.is_file():
        raise ValueError("PowerPoint could not export the deck to PDF")
