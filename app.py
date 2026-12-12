"""
Streamlit web app.  Run with:  streamlit run app.py

Paste or upload notes, generate a quiz (with Claude or offline), take it, see your score,
and download it as Markdown, CSV or JSON.
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from quizgen import export
from quizgen.claude import ClaudeQuizGenerator, QuizGenerationError
from quizgen.models import grade
from quizgen.notes import NotesError, read_notes
from quizgen.offline import OfflineQuizGenerator

EXAMPLE = Path(__file__).parent / "examples" / "how-the-internet-works.md"
LETTERS = "ABCD"

st.set_page_config(page_title="Quiz Generator", page_icon="📝", layout="centered")

st.title("📝 Quiz Generator")
st.caption("Turn your notes into a multiple-choice quiz. Every question is checked against your notes.")

# ---------- Input ----------
with st.sidebar:
    st.header("Settings")
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    mode = st.radio(
        "Question writer",
        ["AI (Claude)", "Offline"],
        index=0 if has_key else 1,
        help="Offline mode makes fill-in-the-blank questions without any API key.",
    )
    if mode == "AI (Claude)" and not has_key:
        st.warning("Set the ANTHROPIC_API_KEY environment variable to use AI mode, or switch to Offline.")
    num = st.slider("Number of questions", 1, 15, 5)
    difficulty = st.select_slider("Difficulty", ["easy", "medium", "hard"], value="medium", disabled=mode == "Offline")

tab_paste, tab_upload = st.tabs(["Paste notes", "Upload a file"])
with tab_paste:
    if st.button("Use example notes (how the internet works)"):
        st.session_state.pasted = EXAMPLE.read_text(encoding="utf-8")
    pasted = st.text_area("Your notes", key="pasted", height=220, placeholder="Paste a few paragraphs of notes…")
with tab_upload:
    uploaded = st.file_uploader("Notes file", type=["txt", "md", "pdf"])

if st.button("Generate quiz", type="primary", use_container_width=True):
    try:
        notes = read_notes(uploaded.getvalue(), uploaded.name) if uploaded else read_notes(pasted or "")
        with st.spinner("Writing questions…"):
            if mode == "Offline":
                quiz = OfflineQuizGenerator(seed=None).generate(notes, num)
            else:
                quiz = ClaudeQuizGenerator().generate(notes, num, difficulty)
        st.session_state.quiz = quiz
        st.session_state.submitted = False
    except (NotesError, QuizGenerationError, ValueError) as exc:
        st.error(str(exc))

# ---------- Quiz ----------
quiz = st.session_state.get("quiz")
if quiz:
    st.divider()
    st.subheader(quiz.title)
    if quiz.dropped:
        st.info(f"{quiz.dropped} question(s) were left out because their source couldn't be found in your notes.")

    answers: list[int | None] = []
    for i, q in enumerate(quiz.questions):
        choice = st.radio(
            f"**{i + 1}. {q.prompt}**",
            options=list(range(4)),
            format_func=lambda j, q=q: f"{LETTERS[j]}) {q.options[j]}",
            index=None,
            key=f"q{i}",
            disabled=st.session_state.get("submitted", False),
        )
        answers.append(choice)
        if st.session_state.get("submitted"):
            if choice == q.answer_index:
                st.success(f"Correct. {q.explanation}")
            else:
                st.error(f"The answer is {LETTERS[q.answer_index]}) {q.answer}. {q.explanation}")

    if not st.session_state.get("submitted"):
        if st.button("Check my answers", type="primary"):
            st.session_state.submitted = True
            st.rerun()
    else:
        result = grade(quiz, answers)
        st.metric("Your score", f"{result.score} / {result.total} ({result.percent}%)")
        if st.button("Try again"):
            for i in range(len(quiz.questions)):
                st.session_state.pop(f"q{i}", None)
            st.session_state.submitted = False
            st.rerun()

    st.divider()
    c1, c2, c3 = st.columns(3)
    c1.download_button("Download Markdown", export.to_markdown(quiz), "quiz.md", "text/markdown")
    c2.download_button("Download CSV", export.to_csv(quiz), "quiz.csv", "text/csv")
    c3.download_button("Download JSON", export.to_json(quiz), "quiz.json", "application/json")
