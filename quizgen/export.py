"""Exporting quizzes: JSON (to reload), Markdown (to print or share) and CSV (for spreadsheets or flashcard apps)."""

from __future__ import annotations

import csv
import io

from .models import Quiz

LETTERS = "ABCD"


def to_json(quiz: Quiz) -> str:
    return quiz.model_dump_json(indent=2)


def from_json(text: str) -> Quiz:
    return Quiz.model_validate_json(text)


def to_markdown(quiz: Quiz, include_answers: bool = True) -> str:
    lines = [f"# {quiz.title}", ""]
    for i, q in enumerate(quiz.questions, 1):
        lines.append(f"**{i}. {q.prompt}**")
        lines.append("")
        lines += [f"- {LETTERS[j]}) {opt}" for j, opt in enumerate(q.options)]
        lines.append("")
    if include_answers:
        lines += ["---", "", "## Answers", ""]
        lines += [f"{i}. **{LETTERS[q.answer_index]}) {q.answer}**: {q.explanation}" for i, q in enumerate(quiz.questions, 1)]
    return "\n".join(lines).rstrip() + "\n"


def to_csv(quiz: Quiz) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["question", "option_a", "option_b", "option_c", "option_d", "answer", "explanation"])
    for q in quiz.questions:
        writer.writerow([q.prompt, *q.options, LETTERS[q.answer_index], q.explanation])
    return buf.getvalue()
