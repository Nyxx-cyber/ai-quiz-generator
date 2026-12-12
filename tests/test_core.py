import json

import pytest
from pydantic import ValidationError

from quizgen import export
from quizgen.grounding import is_grounded, quote_similarity
from quizgen.models import Question, Quiz, grade
from quizgen.notes import NotesError, clean, read_notes, sentences
from quizgen.offline import OfflineQuizGenerator, _numeric_distractors


# ---- Notes ---------------------------------------------------------------------

def test_markdown_is_cleaned_to_plain_text():
    md = "# Title\n\n- **Bold** item with [a link](http://x.y)\n- `code` and _italics_\n"
    assert clean(md) == "Title\n\nBold item with a link\ncode and italics"


def test_headings_are_not_glued_onto_sentences():
    text = "TCP and UDP\nTCP is a protocol that guarantees ordered delivery of data.\n"
    assert sentences(text) == ["TCP is a protocol that guarantees ordered delivery of data."]


def test_short_notes_are_rejected():
    with pytest.raises(NotesError, match="too short"):
        read_notes("Just one line.")


def test_unsupported_files_are_rejected():
    with pytest.raises(NotesError, match="Unsupported"):
        read_notes(b"data", "notes.docx")


def test_pdf_notes_are_read(tmp_path):
    from pypdf import PdfWriter  # build a real PDF with a text layer, no fixtures needed
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
    lines = ["Photosynthesis is the process plants use to turn light into chemical energy.",
             "It happens in the chloroplasts, which contain a green pigment called chlorophyll.",
             "Plants take in carbon dioxide and water, and release oxygen as a by-product of the process."]
    ops = "BT /F1 12 Tf 72 720 Td " + " ".join(f"({line}) Tj 0 -16 Td" for line in lines) + " ET"
    stream = DecodedStreamObject()
    stream.set_data(ops.encode())
    page[NameObject("/Contents")] = writer._add_object(stream)
    path = tmp_path / "notes.pdf"
    with open(path, "wb") as f:
        writer.write(f)

    text = read_notes(path.read_bytes(), "notes.pdf")
    assert "chlorophyll" in text


def test_broken_pdf_gives_a_clear_error():
    with pytest.raises(NotesError, match="PDF"):
        read_notes(b"%PDF-1.4 this is not really a pdf", "broken.pdf")


# ---- Grounding -----------------------------------------------------------------

def test_exact_and_lightly_edited_quotes_are_grounded(notes):
    assert quote_similarity("Bandwidth is the maximum amount of data that can be sent per second.", notes) == 1.0
    assert is_grounded("bandwidth is the max amount of data that can be sent per second", notes)
    assert is_grounded("“DNS works like a phone book for the internet”", notes)  # curly quotes


def test_invented_quotes_are_not_grounded(notes):
    assert not is_grounded("Wi-Fi was invented in Australia in 1997", notes)
    assert not is_grounded("", notes)


# ---- Models & grading ----------------------------------------------------------

def make_question(**overrides):
    data = {"prompt": "What is 2 + 2?", "options": ["3", "4", "5", "6"], "answer_index": 1,
            "explanation": "Basic sums.", "source_quote": "2 + 2 = 4"}
    return Question(**{**data, **overrides})


def test_questions_need_four_distinct_options():
    with pytest.raises(ValidationError):
        make_question(options=["a", "b", "c"])
    with pytest.raises(ValidationError):
        make_question(options=["a", "B", "b", "c"])  # case-insensitive duplicates
    with pytest.raises(ValidationError):
        make_question(answer_index=4)


def test_grading():
    quiz = Quiz(questions=[make_question(), make_question(answer_index=2, options=["1", "2", "3", "4"])])
    result = grade(quiz, [1, None])
    assert (result.score, result.total, result.percent) == (1, 2, 50)
    assert [r.correct for r in result.results] == [True, False]
    with pytest.raises(ValueError):
        grade(quiz, [1])


# ---- Offline generator ---------------------------------------------------------

def test_offline_quiz_answers_all_come_from_the_notes(notes):
    quiz = OfflineQuizGenerator(seed=1).generate(notes, 6)
    assert len(quiz.questions) == 6
    for q in quiz.questions:
        assert "_____" in q.prompt
        assert q.prompt.replace("Fill in the blank: ", "").replace("_____", q.answer) == q.source_quote
        assert is_grounded(q.source_quote, notes)


def test_offline_quiz_is_reproducible_with_a_seed(notes):
    a = OfflineQuizGenerator(seed=42).generate(notes, 5)
    b = OfflineQuizGenerator(seed=42).generate(notes, 5)
    assert a.model_dump() == b.model_dump()


def test_offline_quiz_never_repeats_an_answer(notes):
    quiz = OfflineQuizGenerator(seed=3).generate(notes, 10)
    answers = [q.answer for q in quiz.questions]
    assert len(answers) == len(set(answers))


@pytest.mark.parametrize("term", ["1994", "99%", "4.3", "128"])
def test_numeric_distractors_keep_the_format(term):
    import random
    wrong = _numeric_distractors(term, random.Random(0))
    assert len(wrong) == 3 and term not in wrong
    if term.endswith("%"):
        assert all(w.endswith("%") and 0 < float(w[:-1]) <= 100 for w in wrong)
    if term == "1994":
        assert all(len(w) == 4 for w in wrong)


def test_notes_without_key_terms_fail_politely():
    plain = " ".join(["this sentence is entirely lowercase and has nothing to quiz on at all."] * 10)
    with pytest.raises(ValueError, match="key terms"):
        OfflineQuizGenerator().generate(plain, 3)


# ---- Export --------------------------------------------------------------------

def test_exports(notes):
    quiz = OfflineQuizGenerator(seed=5).generate(notes, 3)
    md = export.to_markdown(quiz)
    assert md.startswith(f"# {quiz.title}") and "## Answers" in md
    assert "## Answers" not in export.to_markdown(quiz, include_answers=False)

    rows = export.to_csv(quiz).strip().split("\n")
    assert rows[0].startswith("question,option_a") and len(rows) == 4

    assert export.from_json(export.to_json(quiz)) == quiz
    assert json.loads(export.to_json(quiz))["source"] == "offline"
