"""quizgen: turn study notes into multiple-choice quizzes, with Claude or fully offline."""

from .claude import ClaudeQuizGenerator, QuizGenerationError
from .models import Question, Quiz, QuizResult, grade
from .notes import NotesError, load_notes, read_notes
from .offline import OfflineQuizGenerator

__all__ = [
    "ClaudeQuizGenerator", "NotesError", "OfflineQuizGenerator", "Question", "Quiz", "QuizGenerationError",
    "QuizResult", "grade", "load_notes", "read_notes",
]
__version__ = "1.0.0"
