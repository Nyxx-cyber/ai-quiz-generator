# Quiz Generator

**Turn your notes into a multiple-choice quiz.** Paste notes or upload a `.txt`, `.md` or `.pdf`, and Claude writes questions from them. Then the app **checks every question against your notes** and throws out any it can't back up. No API key? An offline mode builds fill-in-the-blank questions straight from the text.

Comes with a Streamlit web app and a command-line tool.

![The quiz generator with example notes and a generated quiz](docs/quiz.png)

## Why the grounding check matters

Language models are good at writing quiz questions, and occasionally good at inventing facts. For studying, a wrong "fact" is worse than no question at all. So every AI-written question must include a **verbatim quote** from your notes as its source. `quizgen/grounding.py` then searches the notes for that quote, tolerating small differences in punctuation, case and spacing. Questions whose quote can't be found are dropped, and the app tells you how many.

The AI's output is also **forced into a fixed JSON shape** using tool use (`tool_choice`), then validated with Pydantic. Each question needs exactly four distinct options and a valid answer index. Malformed questions are dropped instead of crashing the app.

## Features

- **Two question writers**
  - **AI (Claude):** varied questions at easy, medium or hard difficulty, each with an explanation.
  - **Offline:** finds sentences with key terms (definitions, acronyms, names, numbers), blanks the term out, and picks look-alike wrong answers from the same notes (acronyms for acronyms, numbers in the same format). Deterministic with a seed.
- **Input** from pasted text, Markdown (cleaned of formatting) or PDF (text layer).
- **Take the quiz** in the browser or the terminal, with instant marking and explanations.
- **Export** to Markdown (printable, with an answer key), CSV (for spreadsheets or flashcard apps) or JSON (to reload).

![Results with explanations and the final score](docs/results.png)

## Quick start

Needs Python 3.11+.

```bash
git clone https://github.com/Nyxx-cyber/ai-quiz-generator.git
cd ai-quiz-generator
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

**Web app**

```bash
streamlit run app.py
```

Click **Use example notes**, choose **Offline**, and press **Generate quiz** to try it without a key.

**AI mode:** get an API key from the [Claude Console](https://console.anthropic.com/) and set it before starting:

```bash
set ANTHROPIC_API_KEY=sk-ant-...      # Windows (PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-...")
export ANTHROPIC_API_KEY=sk-ant-...   # macOS/Linux
```

The default model is `claude-haiku-5-5` (fast and cheap for this job). Override it with `QUIZGEN_MODEL`.

**Command line**

```bash
pip install -e .
quizgen examples/how-the-internet-works.md --offline -n 5      # take it in the terminal
quizgen my-notes.pdf -n 10 --difficulty hard --out quiz.md     # save with Claude
```

## Tests

```bash
pytest
```

33 tests, none of which need an API key or network access:
- **Claude integration:** a fake client checks the request (forced tool call, notes included, difficulty), and that ungrounded or malformed questions are dropped. It also covers missing tool calls, API errors and a missing key.
- **Grounding:** exact quotes, lightly edited quotes, curly quotes and invented quotes.
- **Notes:** Markdown cleaning, heading handling, a real generated PDF, broken PDFs, file-type and length checks.
- **Offline mode:** every answer comes from the notes, results are reproducible, answers never repeat, and number distractors keep their format.
- **Models, grading, exports and the CLI**, including an interactive session.

GitHub Actions runs them on Python 3.11, 3.12 and 3.13.

## Project structure

```
├── app.py                 Streamlit web app
├── quizgen/
│   ├── claude.py          Claude API generator (forced tool use + validation + grounding)
│   ├── offline.py         Offline fill-in-the-blank generator
│   ├── grounding.py       Checks quotes against the notes
│   ├── notes.py           Reads .txt / .md / .pdf and splits sentences
│   ├── models.py          Pydantic models and grading
│   ├── export.py          Markdown, CSV and JSON export
│   └── cli.py             Command-line interface
├── examples/              Sample notes
└── tests/
```

## Ideas for later

- Spaced repetition: re-ask the questions you got wrong.
- Long documents: split into chunks and spread questions across them.
- Export to Anki and Kahoot formats.

## Licence

[MIT](LICENSE) © 2026 Roux Duvenhage
