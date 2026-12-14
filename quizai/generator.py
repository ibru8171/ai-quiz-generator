"""Creates multiple-choice quizzes from study notes, grades answers, gives feedback."""
from __future__ import annotations

import random
import re
from collections import Counter
from typing import Literal

from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from .llm import generate_structured, generate_text


class Question(BaseModel):
    question: str
    options: list[str] = Field(description="Exactly 4 answer options")
    answer_index: int = Field(description="0-based index of the correct option")
    explanation: str = Field(description="Why the answer is correct, citing the notes")
    difficulty: Literal["easy", "medium", "hard"]


class Quiz(BaseModel):
    title: str
    questions: list[Question]


SYSTEM_PROMPT = """You are an expert teacher who writes fair, accurate multiple-choice quizzes.
Rules:
- Base every question only on the provided notes.
- Each question has exactly 4 options, one clearly correct answer, and plausible distractors.
- Mix recall and understanding questions; avoid "all of the above" and trick wording.
- Match the requested grade level and difficulty.
- Vary the position of the correct answer."""


def _valid(question: Question) -> bool:
    return len(question.options) == 4 and 0 <= question.answer_index < 4 and len(set(question.options)) == 4


# ---------------------------------------------------------------- offline mode
def _sentences(notes: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", notes)
    return [p.strip() for p in parts if 8 <= len(p.split()) <= 45]


_EXTRA_STOP = {
    "these", "those", "which", "there", "their", "about", "other", "after", "before", "during",
    "while", "where", "using", "used", "makes", "made", "takes", "place", "called", "known",
    "means", "often", "mainly", "small", "large", "great", "first", "second", "third", "later",
    "between", "within", "through", "include", "including", "produce", "produces", "process",
}
_STOP = set(ENGLISH_STOP_WORDS) | _EXTRA_STOP


def _content(word: str) -> bool:
    w = word.lower()
    return len(w) >= 4 and w not in _STOP and not w.endswith("ly")


def _candidate_terms(notes: str, sentences: list[str]) -> list[tuple[str, str]]:
    """Ranked (term, kind) pairs. kind: 'name', 'number' or 'term'."""
    scores: Counter = Counter()
    kinds: dict[str, str] = {}
    clauses = [(c, n == 0) for sentence in sentences for n, c in enumerate(re.split(r"[,;:()]", sentence))]
    for clause, starts_sentence in clauses:
        words = re.findall(r"[A-Za-z][A-Za-z\-]*|\d{3,4}", clause)
        i = 0
        while i < len(words):  # capitalised phrases and acronyms (not the first word)
            w = words[i]
            if w.isupper() and len(w) >= 2 and not w.isdigit():
                kinds[w] = "name"; scores[w] += 3
            elif (i > 0 or not starts_sentence) and w[:1].isupper() and w.lower() not in _STOP:
                j = i
                while j + 1 < len(words) and (words[j + 1][:1].isupper() or
                                              (words[j + 1] == "of" and j + 2 < len(words) and words[j + 2][:1].isupper())):
                    j += 1
                phrase = " ".join(words[i:j + 1])
                kinds[phrase] = "name"; scores[phrase] += 3
                i = j
            i += 1
        for number in re.findall(r"\b(1[5-9]\d\d|20\d\d)\b", clause):
            kinds[number] = "number"; scores[number] += 2
    lower_words = re.findall(r"[a-z][a-z\-]+", notes.lower())
    counts = Counter(w for w in lower_words if _content(w))
    bigrams = Counter(f"{a} {b}" for a, b in zip(lower_words, lower_words[1:]) if _content(a) and _content(b))
    for bigram, n in bigrams.items():
        if n >= 2:
            kinds.setdefault(bigram, "term"); scores[bigram] += n + 1
    for word, n in counts.items():
        if n >= 2 and not any(word in t.lower() for t in kinds):
            kinds[word] = "term"; scores[word] += n
    return [(t, kinds[t]) for t, _ in scores.most_common()]


def generate_quiz_offline(notes: str, num_questions: int = 5, seed: int = 0) -> Quiz:
    """Fill-in-the-blank multiple choice built from key terms in the notes."""
    rng = random.Random(seed)
    sentences = _sentences(notes)
    if len(sentences) < 2:
        raise ValueError("Please provide more notes (at least a few full sentences).")
    terms = _candidate_terms(notes, sentences)
    questions, used = [], set()
    for term, kind in terms:
        if len(questions) >= num_questions:
            break
        pattern = re.compile(rf"\b{re.escape(term)}\b", 0 if kind == "name" else re.IGNORECASE)
        index = next((i for i, s in enumerate(sentences) if i not in used and pattern.search(s)), None)
        if index is None:
            continue
        sentence = sentences[index].lower()

        def overlaps(t: str) -> bool:  # skip options that overlap the answer or appear in the question
            return t.lower() in term.lower() or term.lower() in t.lower() or t.lower() in sentence

        same = [t for t, k in terms if k == kind and not overlaps(t)]
        other = [t for t, k in terms if k != kind and not overlaps(t)]
        if kind == "number":
            same += [str(int(term) + d) for d in (-3, -2, -1, 1, 2, 3) if str(int(term) + d) not in same]
        pool = same[:8] if len(same) >= 3 else (same + other)[:8]
        if len(pool) < 3:
            continue
        options = rng.sample(pool, 3) + [term]
        rng.shuffle(options)
        questions.append(Question(
            question="Fill in the blank: " + pattern.sub("_____", sentences[index], count=1),
            options=options,
            answer_index=options.index(term),
            explanation=f'From your notes: "{sentences[index]}"',
            difficulty="easy",
        ))
        used.add(index)
    if not questions:
        raise ValueError("Could not find enough key terms in the notes to build a quiz.")
    return Quiz(title="Practice quiz", questions=questions)


# ---------------------------------------------------------------- public API
def generate_quiz(notes: str, num_questions: int = 5, grade_level: str = "high school",
                  difficulty: str = "mixed") -> tuple[Quiz, str]:
    """Return (quiz, source) where source is 'Claude' or 'Rule-based'."""
    prompt = (
        f"Write a quiz with {num_questions} multiple-choice questions for {grade_level} students, "
        f"difficulty: {difficulty}.\n\n<notes>\n{notes}\n</notes>"
    )
    quiz = generate_structured(SYSTEM_PROMPT, prompt, Quiz)
    if quiz is not None:
        quiz.questions = [q for q in quiz.questions if _valid(q)][:num_questions]
        if quiz.questions:
            return quiz, "Claude"
    return generate_quiz_offline(notes, num_questions), "Rule-based"


def grade(quiz: Quiz, answers: list[int | None]) -> dict:
    results = [
        {
            "question": q.question,
            "your_answer": q.options[a] if a is not None else None,
            "correct_answer": q.options[q.answer_index],
            "correct": a == q.answer_index,
            "explanation": q.explanation,
        }
        for q, a in zip(quiz.questions, answers)
    ]
    correct = sum(r["correct"] for r in results)
    return {"score": correct, "total": len(results),
            "percent": round(100 * correct / max(len(results), 1)), "results": results}


TUTOR_PROMPT = """You are a friendly, encouraging tutor. A student just took a quiz.
Using the notes and the questions they got wrong, write short Markdown feedback:
- one line of encouragement based on their score,
- for each mistake, explain the idea simply in 1-2 sentences,
- finish with 2-3 specific things to review. Keep it under 200 words."""


def tutor_feedback(notes: str, report: dict) -> tuple[str, str]:
    """Return (feedback_markdown, source)."""
    wrong = [r for r in report["results"] if not r["correct"]]
    if not wrong:
        return "🎉 Perfect score! You have mastered these notes.", "Rule-based"
    mistakes = "\n".join(
        f"- Q: {r['question']}\n  Student answered: {r['your_answer']}\n  Correct: {r['correct_answer']}"
        for r in wrong
    )
    prompt = (f"Score: {report['score']}/{report['total']}\n\nMistakes:\n{mistakes}\n\n"
              f"<notes>\n{notes}\n</notes>")
    text = generate_text(TUTOR_PROMPT, prompt, max_tokens=3000)
    if text:
        return text, "Claude"
    lines = [f"You scored **{report['score']}/{report['total']}**. Review these points:"]
    lines += [f"- **{r['correct_answer']}** - {r['explanation']}" for r in wrong]
    return "\n".join(lines), "Rule-based"


def to_markdown(quiz: Quiz, with_answers: bool = True) -> str:
    """Printable quiz (and optional answer key) for teachers."""
    lines = [f"# {quiz.title}", ""]
    for n, q in enumerate(quiz.questions, 1):
        lines.append(f"**{n}. {q.question}**")
        lines += [f"   {chr(65 + i)}) {opt}" for i, opt in enumerate(q.options)]
        lines.append("")
    if with_answers:
        lines += ["## Answer key", ""]
        lines += [f"{n}. {chr(65 + q.answer_index)} - {q.explanation}" for n, q in enumerate(quiz.questions, 1)]
    return "\n".join(lines)
