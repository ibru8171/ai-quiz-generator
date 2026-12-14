import os
from pathlib import Path

os.environ["AI_OFFLINE"] = "1"

import pytest

from quizai import generate_quiz, grade, to_markdown, tutor_feedback

NOTES = (Path(__file__).resolve().parent.parent / "samples" / "photosynthesis.txt").read_text(encoding="utf-8")


def test_offline_quiz_is_well_formed():
    quiz, source = generate_quiz(NOTES, num_questions=5)
    assert source == "Rule-based"
    assert len(quiz.questions) == 5
    for q in quiz.questions:
        assert len(q.options) == 4 and len(set(q.options)) == 4
        assert "_____" in q.question
        assert q.options[q.answer_index].lower() not in q.question.lower()


def test_grading():
    quiz, _ = generate_quiz(NOTES, num_questions=4)
    answers = [q.answer_index for q in quiz.questions]
    answers[0] = (answers[0] + 1) % 4
    report = grade(quiz, answers)
    assert report["score"] == 3 and report["total"] == 4 and report["percent"] == 75
    feedback, _ = tutor_feedback(NOTES, report)
    assert "3/4" in feedback


def test_perfect_score_feedback():
    quiz, _ = generate_quiz(NOTES, num_questions=3)
    report = grade(quiz, [q.answer_index for q in quiz.questions])
    assert "Perfect" in tutor_feedback(NOTES, report)[0]


def test_markdown_export_has_answer_key():
    quiz, _ = generate_quiz(NOTES, num_questions=3)
    assert "Answer key" in to_markdown(quiz)


def test_too_short_notes():
    with pytest.raises(ValueError):
        generate_quiz("Too short.", 3)
