from types import SimpleNamespace

import pytest

from quizgen.claude import QUIZ_TOOL, ClaudeQuizGenerator, QuizGenerationError, build_quiz


def q(prompt, options, answer, quote, explanation="Because the notes say so."):
    return {"prompt": prompt, "options": options, "answer_index": answer, "explanation": explanation, "source_quote": quote}


GOOD = q("What does DNS translate names into?", ["IP addresses", "Packets", "Routers", "Cookies"], 0,
         "the Domain Name System translates names like example.com into IP addresses")
GOOD_2 = q("Which protocol suits live video calls?", ["TCP", "UDP", "HTTP", "DNS"], 1,
           "UDP is a faster protocol that sends packets without checking that they arrive")
INVENTED = q("Who invented the internet?", ["Tim Berners-Lee", "Vint Cerf", "Ada Lovelace", "Alan Turing"], 1,
             "Vint Cerf is known as a father of the internet")  # not in the notes
BROKEN = q("Pick one", ["A", "A", "B", "C"], 0, "IPv6 was introduced")  # duplicate options


def test_sends_a_forced_tool_call_with_the_notes(notes, fake_claude):
    client = fake_claude({"title": "Internet basics", "questions": [GOOD]})
    ClaudeQuizGenerator(client=client, model="test-model").generate(notes, 1, "hard")

    call = client.calls[0]
    assert call["model"] == "test-model"
    assert call["tool_choice"] == {"type": "tool", "name": QUIZ_TOOL["name"]}
    assert call["tools"] == [QUIZ_TOOL]
    user_text = call["messages"][0]["content"]
    assert "<notes>" in user_text and "Domain Name System" in user_text
    assert "Hard:" in user_text


def test_valid_grounded_questions_become_a_quiz(notes, fake_claude):
    client = fake_claude({"title": "Internet basics", "questions": [GOOD, GOOD_2]})
    quiz = ClaudeQuizGenerator(client=client).generate(notes, 2)
    assert quiz.title == "Internet basics"
    assert quiz.source == "claude"
    assert [x.answer for x in quiz.questions] == ["IP addresses", "UDP"]
    assert quiz.dropped == 0


def test_invented_and_malformed_questions_are_dropped(notes):
    quiz = build_quiz({"title": "T", "questions": [GOOD, INVENTED, BROKEN, {"prompt": "half a question"}]}, notes, limit=5)
    assert len(quiz.questions) == 1
    assert quiz.dropped == 3


def test_extra_questions_are_trimmed_to_the_number_asked_for(notes):
    quiz = build_quiz({"questions": [GOOD, GOOD_2]}, notes, limit=1)
    assert len(quiz.questions) == 1
    assert quiz.title == "Quiz"  # sensible default when the model leaves the title out


def test_nothing_usable_raises_a_friendly_error(notes, fake_claude):
    with pytest.raises(QuizGenerationError, match="could be checked"):
        ClaudeQuizGenerator(client=fake_claude({"questions": [INVENTED]})).generate(notes, 1)


def test_no_tool_call_in_the_response(notes, fake_claude):
    client = fake_claude(content=[SimpleNamespace(type="text", text="Sure! Here's a quiz...")])
    with pytest.raises(QuizGenerationError, match="didn't return a quiz"):
        ClaudeQuizGenerator(client=client).generate(notes, 1)


def test_api_errors_are_wrapped(notes, fake_claude):
    client = fake_claude(error=ConnectionError("network down"))
    with pytest.raises(QuizGenerationError, match="network down"):
        ClaudeQuizGenerator(client=client).generate(notes, 1)


def test_missing_api_key_is_explained(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(QuizGenerationError, match="ANTHROPIC_API_KEY"):
        ClaudeQuizGenerator()


@pytest.mark.parametrize("n", [0, 21])
def test_question_count_is_bounded(notes, fake_claude, n):
    with pytest.raises(ValueError):
        ClaudeQuizGenerator(client=fake_claude({})).generate(notes, n)
