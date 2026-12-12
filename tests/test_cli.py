from conftest import EXAMPLE

from quizgen.cli import main, take
from quizgen.models import Question, Quiz


def test_offline_quiz_saved_to_markdown(tmp_path, capsys):
    out = tmp_path / "quiz.md"
    assert main([str(EXAMPLE), "--offline", "-n", "4", "--seed", "1", "--out", str(out)]) == 0
    assert "Saved 4 questions" in capsys.readouterr().out
    assert out.read_text(encoding="utf-8").count("Fill in the blank") == 4


def test_missing_file_is_a_clean_error(capsys):
    assert main(["does-not-exist.md", "--offline"]) == 1
    assert "No such file" in capsys.readouterr().err


def test_ai_mode_without_a_key_explains_what_to_do(monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main([str(EXAMPLE)]) == 1
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_taking_a_quiz_in_the_terminal():
    quiz = Quiz(title="Sums", questions=[
        Question(prompt="2 + 2?", options=["3", "4", "5", "6"], answer_index=1, explanation="Four.", source_quote="x"),
        Question(prompt="3 + 3?", options=["6", "7", "8", "9"], answer_index=0, explanation="Six.", source_quote="x"),
    ])
    replies = iter(["z", "b", ""])  # invalid, then B (right), then skip
    output: list[str] = []
    score = take(quiz, ask=lambda _prompt: next(replies), out=output.append)
    assert score == 1
    text = "\n".join(output)
    assert "Please type A, B, C or D." in text
    assert "Correct!" in text
    assert "The answer is A) 6." in text
    assert "You scored 1/2 (50%)." in text
