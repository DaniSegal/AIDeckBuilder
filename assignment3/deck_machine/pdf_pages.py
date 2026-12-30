"""How many pages does a PDF have? Enough for the PDF that PowerPoint writes."""

import re
from pathlib import Path

# A page object. "/Type/Pages", the list of pages, is not one.
PAGE_PATTERN = re.compile(rb"/Type\s*/Page(?![A-Za-z])")


def check_page_count(pdf_file: Path, slide_count: int) -> list[str]:
    pages = len(PAGE_PATTERN.findall(pdf_file.read_bytes()))
    if pages == slide_count:
        return []
    if not pages:
        return [f"The pages of {pdf_file.name} cannot be counted: export it from PowerPoint"]
    return [f"{pdf_file.name} has {pages} pages, the deck has {slide_count} slides"]
