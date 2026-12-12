"""
Command line:

    quizgen notes.md                     # 5 questions with Claude, take the quiz in the terminal
    quizgen notes.md -n 10 --offline     # no API key needed
    quizgen notes.pdf --out quiz.md      # save instead of taking it (.md, .json or .csv)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import export
from .claude import ClaudeQuizGenerator, QuizGenerationError
from .models import Quiz, grade
from .notes import NotesError, load_notes
from .offline import OfflineQuizGenerator

LETTERS = "ABCD"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="quizgen", description="Turn your notes into a multiple-choice quiz.")
    p.add_argument("notes", help="Notes file: .txt, .md or .pdf")
    p.add_argument("-n", "--questions", type=int, default=5, help="Number of questions (1-20, default 5)")
    p.add_argument("-d", "--difficulty", choices=["easy", "medium", "hard"], default="medium")
    p.add_argument("--offline", action="store_true", help="Make fill-in-the-blank questions without the AI")
    p.add_argument("--out", help="Save the quiz to a file (.md, .json or .csv) instead of taking it")
    p.add_argument("--seed", type=int, default=None, help="Random seed for offline mode")
    return p


def make_quiz(args: argparse.Namespace, notes: str) -> Quiz:
    if args.offline:
        return OfflineQuizGenerator(seed=args.seed).generate(notes, args.questions)
    return ClaudeQuizGenerator().generate(notes, args.questions, args.difficulty)


def save(quiz: Quiz, path: str) -> None:
    suffix = Path(path).suffix.lower()
    writers = {".md": export.to_markdown, ".json": export.to_json, ".csv": export.to_csv}
    if suffix not in writers:
        raise SystemExit(f"Can't save as '{suffix}'. Use .md, .json or .csv.")
    Path(path).write_text(writers[suffix](quiz), encoding="utf-8")


def take(quiz: Quiz, ask=input, out=print) -> int:
    """Runs the quiz in the terminal and returns the score."""
    out(f"\n{quiz.title}\n{'=' * len(quiz.title)}")
    answers: list[int | None] = []
    for i, q in enumerate(quiz.questions, 1):
        out(f"\n{i}. {q.prompt}")
        for j, opt in enumerate(q.options):
            out(f"   {LETTERS[j]}) {opt}")
        while True:
            reply = ask("Your answer (A-D, or Enter to skip): ").strip().upper()
            if reply in ("", *LETTERS):
                break
            out("   Please type A, B, C or D.")
        choice = LETTERS.index(reply) if reply else None
        answers.append(choice)
        if choice == q.answer_index:
            out("   Correct!")
        else:
            out(f"   Not quite. The answer is {LETTERS[q.answer_index]}) {q.answer}.")
        out(f"   {q.explanation}")

    result = grade(quiz, answers)
    out(f"\nYou scored {result.score}/{result.total} ({result.percent}%).")
    return result.score


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        notes = load_notes(args.notes)
        quiz = make_quiz(args, notes)
    except (NotesError, QuizGenerationError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if quiz.dropped:
        print(f"Note: {quiz.dropped} question(s) were removed because they couldn't be checked against your notes.", file=sys.stderr)
    if args.out:
        save(quiz, args.out)
        print(f"Saved {len(quiz.questions)} questions to {args.out}")
    else:
        take(quiz)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
