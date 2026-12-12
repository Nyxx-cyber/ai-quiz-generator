"""Loading and cleaning study notes from text, Markdown or PDF."""

from __future__ import annotations

import io
import re
from pathlib import Path

MAX_CHARS = 60_000  # about 15k tokens: plenty for a quiz, and keeps API costs predictable


class NotesError(ValueError):
    """The notes couldn't be read or are too short to quiz on."""


def read_notes(data: bytes | str, filename: str = "notes.txt") -> str:
    """Returns clean plain text from a .txt, .md or .pdf file's contents (or a pasted string)."""
    suffix = Path(filename).suffix.lower()
    if isinstance(data, str):
        text = data
    elif suffix == ".pdf":
        text = _pdf_text(data)
    elif suffix in {".txt", ".md", ".markdown", ""}:
        text = data.decode("utf-8-sig", errors="replace")
    else:
        raise NotesError(f"Unsupported file type '{suffix}'. Use .txt, .md or .pdf.")

    text = clean(text)
    if len(text.split()) < 30:
        raise NotesError("These notes are too short to make a quiz from. Add a few more paragraphs.")
    return text[:MAX_CHARS]


def load_notes(path: str | Path) -> str:
    path = Path(path)
    if not path.exists():
        raise NotesError(f"No such file: {path}")
    return read_notes(path.read_bytes(), path.name)


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader  # imported lazily: only needed for PDFs

    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:  # pypdf raises many different errors for broken files
        raise NotesError("That PDF couldn't be read. Is it password-protected or damaged?") from exc
    if not text.strip():
        raise NotesError("That PDF has no selectable text (it may be a scan). Try copying the text in instead.")
    return text


def clean(text: str) -> str:
    """Strips Markdown syntax and tidies whitespace, keeping paragraph breaks."""
    text = text.replace("\r\n", "\n")
    text = re.sub(r"```.*?```", " ", text, flags=re.S)             # code blocks
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)               # images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)             # links -> link text
    text = re.sub(r"^[ \t]{0,3}#{1,6}[ \t]*", "", text, flags=re.M)    # headings
    text = re.sub(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+", "", text, flags=re.M)  # list markers
    text = re.sub(r"(\*\*|__|\*|_|`)(.+?)\1", r"\2", text)           # bold, italics, inline code
    text = re.sub(r"-(\n)(?=[a-z])", "", text)                       # words hyphenated across lines
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def sentences(text: str) -> list[str]:
    """
    Splits text into sentences (good enough for study notes; not a full NLP tokenizer).
    Short lines without closing punctuation are treated as headings and skipped, so a heading
    doesn't get glued onto the first sentence under it.
    """
    paragraphs: list[str] = []
    current: list[str] = []
    for line in text.split("\n"):
        line = line.strip()
        is_heading = line and not line.endswith((".", "!", "?", ":", ";", ",")) and len(line.split()) < 12
        if not line or is_heading:
            if current:
                paragraphs.append(" ".join(current))
                current = []
            continue
        current.append(line)
    if current:
        paragraphs.append(" ".join(current))

    out: list[str] = []
    for para in paragraphs:
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])", para)
        out += [p.strip() for p in parts if len(p.split()) >= 5]
    return out
