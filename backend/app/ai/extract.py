"""Plain text out of uploaded files, for the AI to search and read.

The text is DATA (rule 8): it is only ever put inside marked blocks of a prompt,
never treated as instructions. Reading is best effort: a file that cannot be read
gives "" and the rest carries on. Images are read by Tesseract (OCR) when the
image_ocr feature is on.
"""

import logging
import re
import subprocess
from pathlib import Path

from app.complaints.uploads import DOCX_TYPE, PPTX_TYPE
from app.config import Settings

log = logging.getLogger("smartdesk.ai")

MAX_CHARS = 20_000
MAX_PDF_PAGES = 30
IMAGE_TYPES = {"image/png", "image/jpeg"}


def _txt(path: Path) -> str:
    raw = path.read_bytes()[: MAX_CHARS * 4]
    return raw.decode("utf-8", errors="replace")


def _pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(path)
    return "\n".join((page.extract_text() or "") for page in reader.pages[:MAX_PDF_PAGES])


def _docx(path: Path) -> str:
    from docx import Document

    document = Document(path)
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(lines)


def _pptx(path: Path) -> str:
    from pptx import Presentation

    lines = []
    for slide in Presentation(path).slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                lines.append(shape.text_frame.text)
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    lines.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(lines)


def ocr(path: Path, config: Settings) -> str:
    try:
        result = subprocess.run(
            [config.tesseract_cmd, str(path), "stdout", "-l", config.ocr_languages],
            capture_output=True, timeout=60, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        log.warning("OCR did not run: %s", type(error).__name__)
        return ""
    return result.stdout.decode("utf-8", errors="replace") if result.returncode == 0 else ""


def tidy(text: str) -> str:
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()[:MAX_CHARS]


def text_of(path: Path | None, content_type: str, config: Settings) -> str:
    if path is None or not path.is_file():
        return ""
    try:
        if content_type == "text/plain":
            text = _txt(path)
        elif content_type == "application/pdf":
            text = _pdf(path)
        elif content_type == DOCX_TYPE:
            text = _docx(path)
        elif content_type == PPTX_TYPE:
            text = _pptx(path)
        elif content_type in IMAGE_TYPES and config.feature_image_ocr:
            text = ocr(path, config)
        else:
            return ""
    except Exception as error:  # a damaged or unusual file: skip it, never crash
        log.warning("could not read text of a %s file: %s", content_type, type(error).__name__)
        return ""
    return tidy(text)


def split(text: str, size: int = 800, overlap: int = 120) -> list[str]:
    """Pieces of about `size` characters, cut between words (line breaks are kept, so
    numbered steps stay readable), each sharing a little text with the previous one
    so a step is never cut in half unseen."""
    words = re.findall(r"\S+\s*", text.strip())  # each word with the space after it
    pieces, start = [], 0
    while start < len(words):
        length, end = 0, start
        while end < len(words) and (length + len(words[end]) <= size or end == start):
            length += len(words[end])
            end += 1
        pieces.append("".join(words[start:end]).strip())
        if end >= len(words):
            break
        back, kept = end, 0
        while back > start + 1 and kept + len(words[back - 1]) <= overlap:
            back -= 1
            kept += len(words[back])
        start = back
    return pieces
