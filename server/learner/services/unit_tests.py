"""The unit test (ФТ-12): the gate between one unit and the next.

It opens when every lesson of the unit is completed. Its questions come from
the question bank of the whole unit and are frozen in a ``quiz`` of the
student's own (author = the student, no group, ``topic_id`` = the unit), so a
sitting is graded against what it showed. A student passes with
``PASS_SCORE`` percent; until then the first lesson of the next unit stays
locked. A failed test can be taken again, each time with another draw from
the bank, and the best score counts.

A unit with no test questions in the bank has no test and does not lock the
next one.
"""

from __future__ import annotations

import hashlib
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...content.services import question_bank as bank
from ...core.constants import AttemptKind, AttemptStatus, ProgressStatus
from ...core.errors import ApiError
from ...core.models import UserAccount
from ..models.assessment import Quiz, QuizQuestion
from ..models.personal import Attempt
from . import quizzes

PASS_SCORE = 70
QUESTIONS = 10


def _unit_quizzes(user_id: int):
    return select(Quiz.id).where(Quiz.author_id == user_id, Quiz.study_group_id.is_(None), Quiz.topic_id.is_not(None))


def results(session: Session, user_id: int) -> dict[int, dict[str, Any]]:
    """Per unit: how many sittings were handed in and the best score."""
    rows = session.execute(
        select(Quiz.topic_id, func.count(Attempt.id), func.max(Attempt.score))
        .join(Attempt, Attempt.quiz_id == Quiz.id)
        .where(Quiz.id.in_(_unit_quizzes(user_id)), Attempt.user_id == user_id,
               Attempt.kind == AttemptKind.QUIZ, Attempt.status == AttemptStatus.SUBMITTED)
        .group_by(Quiz.topic_id)
    ).all()
    return {topic: {"attempts": n, "best_score": best, "passed": (best or 0) >= PASS_SCORE} for topic, n, best in rows}


def passed_units(session: Session, user_id: int) -> set[int]:
    return {topic for topic, r in results(session, user_id).items() if r["passed"]}


def _lessons_done(session: Session, user: UserAccount, topic_id: int) -> bool:
    from .progress import _statuses, course_order  # local import: progress imports this module

    lessons = [st.lesson.id for st in course_order(session) if st.topic.id == topic_id]
    done = _statuses(session, user.id)
    return bool(lessons) and all(
        lid in done and done[lid].status == ProgressStatus.COMPLETED for lid in lessons
    )


def status(session: Session, user: UserAccount, topic_id: int, questions: int | None = None) -> dict[str, Any]:
    if questions is None:
        questions = bank.questions_per_unit(session).get(topic_id, 0)
    mine = results(session, user.id).get(topic_id, {"attempts": 0, "best_score": None, "passed": False})
    return {
        "topic_id": topic_id, "exists": questions > 0, "question_count": min(QUESTIONS, questions),
        "available": questions > 0 and _lessons_done(session, user, topic_id),
        "pass_score": PASS_SCORE, **mine,
    }


def _seed(user_id: int, topic_id: int, sitting: int) -> int:
    digest = hashlib.sha256(f"unit:{user_id}:{topic_id}:{sitting}".encode()).digest()
    return int.from_bytes(digest[:4], "big") % 2**31


def start(session: Session, user: UserAccount, topic_id: int) -> dict[str, Any]:
    title = bank.unit_title(session, topic_id)
    if title is None:
        raise ApiError(404, "unit_not_found", "Unit not found.")
    state = status(session, user, topic_id)
    if not state["exists"]:
        raise ApiError(404, "no_unit_test", "This unit has no test yet.")
    if not state["available"]:
        raise ApiError(403, "unit_test_locked", "Finish every lesson of the unit first.")

    from .attempts import one_at_a_time

    one_at_a_time(session, f"unit:{user.id}:{topic_id}")
    open_sitting = session.scalars(
        select(Attempt).where(Attempt.user_id == user.id, Attempt.kind == AttemptKind.QUIZ,
                              Attempt.status == AttemptStatus.IN_PROGRESS,
                              Attempt.quiz_id.in_(_unit_quizzes(user.id).where(Quiz.topic_id == topic_id)))
    ).first()
    if open_sitting is not None:
        return {**quizzes.paper(session, user, open_sitting), **state}

    sittings = session.scalar(
        select(func.count()).select_from(Quiz).where(Quiz.id.in_(_unit_quizzes(user.id).where(Quiz.topic_id == topic_id)))
    ) or 0
    seed = _seed(user.id, topic_id, sittings)
    questions = bank.pick(session, topic_id=topic_id, count=QUESTIONS, seed=seed)
    quiz = Quiz(author_id=user.id, study_group_id=None, topic_id=topic_id, title=f"Итоговый тест: {title}",
                question_count=len(questions), kinds=sorted({q.kind for q in questions}), seed=seed,
                content_version=bank.version(session), source="procedural", status="approved")
    quiz.questions = [
        QuizQuestion(position=i, kind=q.kind, exercise_id=q.exercise_id, lexeme_id=q.lexeme_id,
                     verb_form_id=q.verb_form_id, grammar_code=q.grammar_code,
                     prompt_snapshot=q.prompt, options_snapshot=q.grading, correct_snapshot=q.correct)
        for i, q in enumerate(questions, start=1)
    ]
    session.add(quiz)
    session.flush()
    attempt = quizzes.open_attempt(session, user, quiz.id)
    return {**quizzes.paper(session, user, attempt), **state}
