"""Quiz data models. Pydantic validates everything, including whatever the AI sends back."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Difficulty = Literal["easy", "medium", "hard"]


class Question(BaseModel):
    prompt: str = Field(min_length=5, max_length=500)
    options: list[str] = Field(min_length=4, max_length=4)
    answer_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=1, max_length=800)
    source_quote: str = Field(min_length=1, max_length=600, description="Text from the notes that supports the answer")
    grounded: bool = True  # set by the grounding check, not by the generator

    @field_validator("options")
    @classmethod
    def options_are_distinct(cls, options: list[str]) -> list[str]:
        cleaned = [o.strip() for o in options]
        if any(not o for o in cleaned):
            raise ValueError("options can't be empty")
        if len({o.casefold() for o in cleaned}) != len(cleaned):
            raise ValueError("options must all be different")
        return cleaned

    @property
    def answer(self) -> str:
        return self.options[self.answer_index]


class Quiz(BaseModel):
    title: str = "Quiz"
    questions: list[Question]
    source: str = Field(default="offline", description="'claude' or 'offline'")
    dropped: int = Field(default=0, description="Questions removed because they failed validation or grounding")

    @model_validator(mode="after")
    def has_questions(self) -> "Quiz":
        if not self.questions:
            raise ValueError("a quiz needs at least one question")
        return self


class QuestionResult(BaseModel):
    question: Question
    chosen: int | None
    correct: bool


class QuizResult(BaseModel):
    results: list[QuestionResult]

    @property
    def score(self) -> int:
        return sum(r.correct for r in self.results)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def percent(self) -> int:
        return round(100 * self.score / self.total) if self.total else 0


def grade(quiz: Quiz, answers: list[int | None]) -> QuizResult:
    """Marks a quiz. `answers` holds the chosen option index per question (None = skipped)."""
    if len(answers) != len(quiz.questions):
        raise ValueError(f"expected {len(quiz.questions)} answers, got {len(answers)}")
    return QuizResult(results=[
        QuestionResult(question=q, chosen=a, correct=a == q.answer_index)
        for q, a in zip(quiz.questions, answers)
    ])
