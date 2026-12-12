"""
Offline quiz generation: no API key, no network.

Makes fill-in-the-blank questions from the notes themselves. It finds sentences that contain a
key term (a defined term, a name, an acronym or a number), blanks the term out, and uses other
terms of the same kind from the notes as the wrong answers. Simpler than the AI version, but
always available, deterministic, and every answer comes straight from the notes.
"""

from __future__ import annotations

import random
import re
from collections import Counter
from dataclasses import dataclass

from .models import Question, Quiz
from .notes import sentences

STOPWORDS = {
    "The", "A", "An", "This", "That", "These", "Those", "It", "Its", "In", "On", "At", "For", "And", "But", "Or",
    "If", "When", "While", "As", "By", "With", "From", "To", "Of", "We", "You", "They", "He", "She", "I", "Each",
    "Every", "Some", "Most", "Many", "All", "There", "Here", "However", "Because", "So", "Then", "After", "Before",
}

DEFINITION = re.compile(r"^(?:A |An |The )?([A-Z][\w\-]*(?: [\w\-]+){0,3}?) (?:is|are|was|were|means|refers to)\b(?! not)")
ACRONYM = re.compile(r"\b(?:[A-Z]{2,6}s?|[A-Z]{1,4}[a-z]?v?\d{1,2})\b")
NUMBER = re.compile(r"\b\d{1,3}(?:[ ,]\d{3})*(?:\.\d+)?%?|\b\d{4}\b")
PROPER = re.compile(r"(?<!^)(?<![.!?] )\b[A-Z][a-z]+(?: [A-Z][a-z]+){0,2}\b")


@dataclass(frozen=True)
class Candidate:
    sentence: str
    term: str
    kind: str  # "term" or "number"


def _candidates(sentence: str) -> list[Candidate]:
    found: list[Candidate] = []
    if m := DEFINITION.match(sentence):
        term = m.group(1)
        if term.split()[0] not in STOPWORDS:
            found.append(Candidate(sentence, term, "term"))
    found += [Candidate(sentence, m.group(0), "term") for m in ACRONYM.finditer(sentence)]
    found += [Candidate(sentence, m.group(0), "term") for m in PROPER.finditer(sentence) if m.group(0).split()[0] not in STOPWORDS]
    found += [Candidate(sentence, m.group(0), "number") for m in NUMBER.finditer(sentence)]
    return found


def _style(term: str) -> str:
    """Rough shape of a term, so wrong answers look like the right one (acronym vs phrase vs word)."""
    if re.fullmatch(r"[A-Z0-9]{2,6}s?|[A-Z]{1,4}[a-z]?v?\d{1,2}", term):
        return "acronym"
    return "phrase" if " " in term else "word"


def _numeric_distractors(term: str, rng: random.Random) -> list[str]:
    """Plausible wrong numbers near the right one, kept in the same format (years stay years, % stays %)."""
    pct = term.endswith("%")
    raw = term.rstrip("%").replace(",", "").replace(" ", "")
    value = float(raw)
    is_int = value.is_integer() and "." not in raw
    is_year = is_int and 1000 <= value <= 2100 and not pct
    steps = [-10, -5, -3, -2, -1, 1, 2, 3, 5, 10] if is_year else [-0.5, -0.25, 0.25, 0.5, 1.0, 2.0, -0.75, 0.75]
    out: list[str] = []
    for step in rng.sample(steps, len(steps)):
        alt = value + step if is_year else value * (1 + step)
        if alt <= 0 or (pct and alt > 100):
            continue
        text = f"{int(round(alt))}" if is_int else f"{alt:.1f}"
        if pct:
            text += "%"
        if text != term and text not in out:
            out.append(text)
        if len(out) == 3:
            break
    return out


class OfflineQuizGenerator:
    def __init__(self, seed: int | None = 7):
        self.rng = random.Random(seed)

    def generate(self, notes: str, num_questions: int = 5, title: str = "Quiz from your notes") -> Quiz:
        if not 1 <= num_questions <= 20:
            raise ValueError("num_questions must be between 1 and 20")

        sents = sentences(notes)
        per_sentence = [(s, _candidates(s)) for s in sents]
        terms = Counter(c.term for _, cands in per_sentence for c in cands if c.kind == "term")
        term_pool = [t for t, _ in terms.most_common()]

        picked: list[tuple[int, Question]] = []
        used_terms: set[str] = set()
        # Visit sentences in random order so questions come from across the whole document,
        # then present them in the order they appear in the notes.
        order = list(range(len(per_sentence)))
        self.rng.shuffle(order)
        for idx in order:
            if len(picked) >= num_questions:
                break
            sentence, cands = per_sentence[idx]
            for cand in cands:  # definitions first, then acronyms, names, numbers
                if cand.term in used_terms or len(cand.term) < 2:
                    continue
                if cand.kind == "number":
                    wrong = _numeric_distractors(cand.term, self.rng)
                else:
                    pool = [t for t in term_pool if t != cand.term and t.casefold() not in sentence.casefold()
                            and t.casefold() not in cand.term.casefold() and cand.term.casefold() not in t.casefold()]
                    same_style = [t for t in pool if _style(t) == _style(cand.term)]
                    # Prefer look-alike terms; fall back to any terms if there aren't three.
                    wrong = (same_style if len(same_style) >= 3 else same_style + [t for t in pool if t not in same_style])[:8]
                    head, tail = wrong[:3], wrong[3:]
                    self.rng.shuffle(tail)
                    wrong = (head + tail)[:6]
                    self.rng.shuffle(wrong)
                    wrong = wrong[:3]
                if len(wrong) < 3:
                    continue

                blanked = sentence.replace(cand.term, "_____", 1)
                options = [cand.term, *wrong]
                self.rng.shuffle(options)
                try:
                    picked.append((idx, Question(
                        prompt=f"Fill in the blank: {blanked}",
                        options=options,
                        answer_index=options.index(cand.term),
                        explanation=f"From your notes: \u201c{sentence}\u201d",
                        source_quote=sentence,
                    )))
                except ValueError:
                    continue
                used_terms.add(cand.term)
                break

        questions = [q for _, q in sorted(picked, key=lambda pair: pair[0])]
        if not questions:
            raise ValueError("Couldn't find enough key terms in these notes for an offline quiz. Try AI mode, or add more detail.")
        return Quiz(title=title, questions=questions, source="offline")
