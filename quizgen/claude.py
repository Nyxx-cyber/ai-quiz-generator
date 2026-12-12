"""Quiz generation with the Claude API."""

from __future__ import annotations

import os
from typing import Any

from pydantic import ValidationError

from .grounding import is_grounded
from .models import Difficulty, Question, Quiz

DEFAULT_MODEL = os.environ.get("QUIZGEN_MODEL", "claude-haiku-5-5")

# Forcing the model to "call" this tool makes it return JSON in exactly this shape,
# instead of free text that would need fragile parsing.
QUIZ_TOOL: dict[str, Any] = {
    "name": "save_quiz",
    "description": "Save a multiple-choice quiz written from the user's notes.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "Short title for the quiz, based on the notes' topic."},
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "prompt": {"type": "string"},
                        "options": {"type": "array", "items": {"type": "string"}, "minItems": 4, "maxItems": 4},
                        "answer_index": {"type": "integer", "minimum": 0, "maximum": 3},
                        "explanation": {"type": "string", "description": "One or two sentences on why the answer is right."},
                        "source_quote": {"type": "string", "description": "A short verbatim quote from the notes that supports the answer."},
                    },
                    "required": ["prompt", "options", "answer_index", "explanation", "source_quote"],
                },
            },
        },
        "required": ["title", "questions"],
    },
}

SYSTEM = (
    "You write fair multiple-choice quiz questions that help someone study their own notes. "
    "Use only facts stated in the notes: never add outside knowledge. Each question has exactly four options, "
    "one clearly correct answer, and three plausible wrong answers of similar length and style. Vary where the "
    "correct answer appears. Avoid 'all of the above' and trick wording. For source_quote, copy a short phrase "
    "or sentence from the notes word for word."
)

DIFFICULTY_HINT = {
    "easy": "Easy: test key definitions and facts stated directly in the notes.",
    "medium": "Medium: mix recall with questions that need understanding of how ideas relate.",
    "hard": "Hard: focus on applying and connecting ideas; wrong answers should be close but clearly wrong given the notes.",
}


class QuizGenerationError(RuntimeError):
    """Raised when the API call fails or returns nothing usable."""


class ClaudeQuizGenerator:
    """
    Writes quizzes with Claude. Pass a client to reuse one (or a fake one in tests);
    otherwise one is created from the ANTHROPIC_API_KEY environment variable.
    """

    def __init__(self, client: Any | None = None, model: str = DEFAULT_MODEL):
        if client is None:
            from anthropic import Anthropic  # imported lazily so offline mode works without the SDK configured

            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise QuizGenerationError("Set the ANTHROPIC_API_KEY environment variable, or use offline mode.")
            client = Anthropic()
        self.client = client
        self.model = model

    def generate(self, notes: str, num_questions: int = 5, difficulty: Difficulty = "medium") -> Quiz:
        if not 1 <= num_questions <= 20:
            raise ValueError("num_questions must be between 1 and 20")

        prompt = (
            f"Write {num_questions} questions from these notes. {DIFFICULTY_HINT[difficulty]}\n\n"
            f"<notes>\n{notes}\n</notes>"
        )
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4000,
                system=SYSTEM,
                tools=[QUIZ_TOOL],
                tool_choice={"type": "tool", "name": QUIZ_TOOL["name"]},
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as exc:  # network, auth, rate limits: all reported the same way to the user
            raise QuizGenerationError(f"The Claude API request failed: {exc}") from exc

        payload = next((b.input for b in response.content if getattr(b, "type", None) == "tool_use"), None)
        if not isinstance(payload, dict):
            raise QuizGenerationError("Claude didn't return a quiz. Please try again.")
        return build_quiz(payload, notes, limit=num_questions)


def build_quiz(payload: dict[str, Any], notes: str, limit: int) -> Quiz:
    """
    Turns the model's JSON into a Quiz, keeping only questions that validate and whose
    source quote really appears in the notes.
    """
    kept: list[Question] = []
    dropped = 0
    for raw in payload.get("questions") or []:
        try:
            question = Question.model_validate(raw)
        except ValidationError:
            dropped += 1
            continue
        if not is_grounded(question.source_quote, notes):
            dropped += 1
            continue
        kept.append(question)

    if not kept:
        raise QuizGenerationError("None of the generated questions could be checked against your notes. Please try again.")
    title = str(payload.get("title") or "Quiz").strip()[:120]
    return Quiz(title=title, questions=kept[:limit], source="claude", dropped=dropped)
