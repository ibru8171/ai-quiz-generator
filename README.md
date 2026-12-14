# 📝 AI Quiz Generator & Tutor

> Turns lecture notes or a textbook section into a quiz in seconds, marks it, and gives each student personal tutor feedback.

[![tests](https://github.com/ibru8171/ai-quiz-generator/actions/workflows/tests.yml/badge.svg)](https://github.com/ibru8171/ai-quiz-generator/actions/workflows/tests.yml) ![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![Streamlit](https://img.shields.io/badge/UI-Streamlit-red) ![Claude](https://img.shields.io/badge/LLM-Claude-orange) ![License: MIT](https://img.shields.io/badge/license-MIT-green)

![📝 AI Quiz Generator & Tutor screenshot](docs/screenshot.png)

## The problem it solves

Teachers spend hours writing practice questions, and students revise passively by re-reading. This tool
turns any notes into a multiple-choice quiz at the right grade level, marks it instantly, and explains
each mistake like a tutor would.

## Features

- Paste notes or upload **.txt / .pdf** (two sample topics included).
- Choose the **number of questions, grade level and difficulty**.
- Take the quiz in the browser, with **instant marking** and an explanation for every question.
- **Tutor feedback** on the questions answered wrong.
- Export a **printable quiz with answer key** (Markdown) or **JSON** for LMS import.
- **Offline mode**: builds fill-in-the-blank multiple-choice questions from key terms (names,
  acronyms, dates, repeated concepts), with distractors of the same kind.

## How it works

```
notes ──► Claude structured output (Quiz schema, validated) ──► quiz
  │                     │ (unavailable)
  └─► key-term mining (proper nouns, acronyms, years, repeated terms) ──► cloze MCQs
answers ──► grader ──► score + explanations ──► Claude / rules ──► tutor feedback
```

Every question Claude writes is checked: it must have 4 distinct options and a valid answer index.

## Quick start

```bash
git clone https://github.com/ibru8171/ai-quiz-generator.git
cd ai-quiz-generator
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. **It works without any API key**: the machine-learning
and rule-based parts run fully offline.

### Turn on the Claude features (optional)

With Claude enabled, you get understanding-level questions, plausible distractors and a real tutor's feedback.

Sign in once with the Anthropic CLI (`ant auth login`), **or** set an API key from
https://console.anthropic.com:

```bash
# macOS/Linux
export ANTHROPIC_API_KEY=sk-ant-...
# Windows PowerShell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
```

| Variable | Default | Purpose |
|---|---|---|
| `CLAUDE_MODEL` | `claude-opus-5-5` | Claude model to use |
| `CLAUDE_EFFORT` | `medium` | Reasoning effort: `low`, `medium`, `high`, `xhigh`, `max` |
| `AI_OFFLINE` | unset | Set to `1` to force offline mode |

If Claude declines a request, the API retries it automatically on a fallback model (server-side
fallback). If Claude is unreachable, the app falls back to its built-in logic, so it never breaks.

## Run the tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Project structure

```
quizai/
  generator.py  quiz generation (Claude + offline), grading, tutor feedback, export
  llm.py        Claude helper with offline fallback
samples/        sample notes
app.py          Streamlit UI
tests/          pytest suite
```

## Limitations

- Offline questions are fill-in-the-blank recall questions. Claude produces richer questions.
- Teachers should review AI-generated questions before using them in graded tests.

## License

MIT. See [LICENSE](LICENSE).
