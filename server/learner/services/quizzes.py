"""Taking a test set as homework.

The questions come from ``quiz_question``: the copy frozen when the teacher
set the test. ``correct_snapshot`` never leaves the server. Each question is
answered once (a unique index); the verdict is not shown until the test is
finished, so a student cannot probe answers one by one. Unanswered questions
count as wrong.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...content.services import question_bank as bank
from ...core.constants import AttemptKind, AttemptStatus
from ...core.errors import ApiError
from ...core.models import UserAccount
from ..models.assessment import Quiz, QuizQuestion
from ..models.personal import Attempt, AttemptAnswer
from . import assignments
from . import attempts as attempts_module


def _now() -> datetime:
    return datetime.now(UTC)


def _questions(session: Session, quiz_id: int) -> list[QuizQuestion]:
    return list(session.scalars(select(QuizQuestion).where(QuizQuestion.quiz_id == quiz_id).order_by(QuizQuestion.position)))


def _answers(session: Session, attempt_id: int) -> dict[int, AttemptAnswer]:
    rows = session.scalars(select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt_id))
    return {r.quiz_question_id: r for r in rows if r.quiz_question_id is not None}


def start(session: Session, student: UserAccount, assignment_id: int) -> dict[str, Any]:
    assignment, row = assignments.for_student(session, student, assignment_id)
    if assignment.assignment_type != "quiz" or assignment.quiz_id is None:
        raise ApiError(422, "not_a_quiz", "This assignment is not a test.")
    if row.status == assignments.COMPLETED:
        raise ApiError(409, "quiz_done", "You have already handed this test in.")
    attempt = open_attempt(session, student, assignment.quiz_id)
    assignments.mark_started(row)
    return {**paper(session, student, attempt), "assignment_id": assignment.id}


def open_attempt(session: Session, student: UserAccount, quiz_id: int) -> Attempt:
    """The student's open sitting of this test, or a new one."""
    attempts_module.one_at_a_time(session, f"attempt:{student.id}:quiz:{quiz_id}")
    attempt = session.scalars(
        select(Attempt).where(Attempt.user_id == student.id, Attempt.quiz_id == quiz_id,
                              Attempt.kind == AttemptKind.QUIZ, Attempt.status == AttemptStatus.IN_PROGRESS)
    ).first()
    if attempt is None:
        attempt = Attempt(user_id=student.id, kind=AttemptKind.QUIZ, status=AttemptStatus.IN_PROGRESS,
                          quiz_id=quiz_id, started_at=_now())
        session.add(attempt)
        session.flush()
    return attempt


def paper(session: Session, student: UserAccount, attempt: Attempt) -> dict[str, Any]:
    """The questions of a sitting, in the student's language, without answers."""
    answered = _answers(session, attempt.id)
    quiz = session.get(Quiz, attempt.quiz_id)
    return {
        "attempt_id": attempt.id, "title": quiz.title,
        "questions": [
            {"id": q.id, "position": q.position, "answered": q.id in answered,
             **bank.localize(q.prompt_snapshot, student.explain_lang, student.fallback_lang)}
            for q in _questions(session, quiz.id)
        ],
    }


def _own_quiz_attempt(session: Session, student: UserAccount, attempt_id: int) -> Attempt:
    attempt = session.get(Attempt, attempt_id)
    if attempt is None or attempt.user_id != student.id or attempt.kind != AttemptKind.QUIZ:
        raise ApiError(404, "attempt_not_found", "Attempt not found.")
    return attempt


def answer(session: Session, student: UserAccount, attempt_id: int, client_token: uuid.UUID,
           question_id: int, given: dict) -> dict[str, Any]:
    attempt = _own_quiz_attempt(session, student, attempt_id)
    existing = _answers(session, attempt.id).get(question_id)
    if existing is not None:
        if existing.client_token == client_token:
            return {"answer_id": existing.id, "saved": True}
        raise ApiError(409, "already_answered", "This question is already answered.")
    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise ApiError(409, "attempt_closed", "This test is handed in; answers are no longer accepted.")
    question = session.get(QuizQuestion, question_id)
    if question is None or question.quiz_id != attempt.quiz_id:
        raise ApiError(404, "question_not_found", "Question not found.")
    ok, code, _ = bank.grade_frozen(question.options_snapshot, question.correct_snapshot, given)
    row = AttemptAnswer(
        attempt_id=attempt.id, client_token=client_token, quiz_question_id=question.id,
        exercise_id=question.exercise_id, lexeme_id=question.lexeme_id, verb_form_id=question.verb_form_id,
        grammar_code=question.grammar_code, error_code=code, is_correct=ok, answer=given,
        question_snapshot=question.prompt_snapshot, answered_at=_now(),
    )
    session.add(row)
    session.flush()
    return {"answer_id": row.id, "saved": True}


def finish(session: Session, student: UserAccount, attempt_id: int) -> dict[str, Any]:
    attempt = _own_quiz_attempt(session, student, attempt_id)
    questions = _questions(session, attempt.quiz_id)
    answers = _answers(session, attempt.id)
    correct = sum(1 for q in questions if q.id in answers and answers[q.id].is_correct)
    total = len(questions)
    score = round(100 * correct / total) if total else 0
    if attempt.status == AttemptStatus.IN_PROGRESS:
        attempt.status = AttemptStatus.SUBMITTED
        attempt.completed_at = _now()
        attempt.score = score
        for a, row, _ in assignments._visible(session, student):
            if a.quiz_id == attempt.quiz_id:
                assignments.complete(row, score)
        session.flush()
    results = []
    for q in questions:
        given = answers.get(q.id)
        _, _, texts = bank.grade_frozen(q.options_snapshot, q.correct_snapshot, given.answer if given else {})
        results.append({
            "question_id": q.id, "position": q.position, "answered": given is not None,
            "is_correct": bool(given and given.is_correct), "expected": q.correct_snapshot,
            "feedback": None if given and given.is_correct
            else bank.feedback_text(texts, student.explain_lang, student.fallback_lang),
        })
    result = {"attempt_id": attempt.id, "score": attempt.score, "correct": correct, "total": total, "results": results}
    quiz = session.get(Quiz, attempt.quiz_id)
    if quiz is not None and quiz.topic_id is not None and quiz.study_group_id is None:
        from .unit_tests import PASS_SCORE  # local import: unit_tests builds on this module

        # A unit test (ФТ-12): passing it opens the next unit.
        result["unit"] = {"topic_id": quiz.topic_id, "passed": (attempt.score or 0) >= PASS_SCORE,
                          "pass_score": PASS_SCORE}
    return result
