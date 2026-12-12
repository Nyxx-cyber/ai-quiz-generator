"""
Grounding check: does each question's quoted source actually appear in the notes?

Language models sometimes invent "facts". Every AI-written question has to quote the line of the
notes it came from, and this module checks the quote is really there (allowing for small
differences in punctuation, case and whitespace). Questions that fail are dropped.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

THRESHOLD = 0.85


def _normalise(s: str) -> str:
    s = s.casefold()
    s = re.sub(r"[‘’]", "'", s)              # curly apostrophes -> straight
    s = re.sub(r"[^\w\s']", " ", s)                     # punctuation (including double quotes) -> space
    s = re.sub(r"(?<!\w)'|'(?!\w)", " ", s)             # quote marks, but keep apostrophes inside words
    return re.sub(r"\s+", " ", s).strip()


def quote_similarity(quote: str, notes: str) -> float:
    """Best match (0 to 1) between the quote and any same-length stretch of the notes."""
    q, n = _normalise(quote), _normalise(notes)
    if not q:
        return 0.0
    if q in n:
        return 1.0
    words_q, words_n = q.split(), n.split()
    size = len(words_q)
    if size > len(words_n):
        return SequenceMatcher(None, q, n).ratio()

    # Only compare windows that share the quote's rarest-looking word, to keep this fast on long notes.
    anchor = max(words_q, key=len)
    best = 0.0
    for i, word in enumerate(words_n):
        if word != anchor:
            continue
        start = max(0, i - size)
        for j in range(start, min(i + 1, len(words_n) - size + 1)):
            window = " ".join(words_n[j:j + size])
            best = max(best, SequenceMatcher(None, q, window).ratio())
            if best >= 0.999:
                return best
    return best


def is_grounded(quote: str, notes: str, threshold: float = THRESHOLD) -> bool:
    return quote_similarity(quote, notes) >= threshold
