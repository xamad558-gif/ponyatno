"""Practice attempts: start, answer, finish (ФТ-2, ФТ-3, ФТ-4, ФТ-6).

The verdict is always computed here, by the content subsystem's checker; a
verdict sent by the browser is never read (Д-28). A retried request with the
same ``client_token`` returns the first result instead of a second row.
Another student's attempt answers 404, not 403: its existence is not told.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ...content.services import question_bank as bank
from ...content.services.grading import UnknownExercise, Verdict, check
from ...content.services.lesson_read import published_lesson
from ...core.constants import AnswerMode, AttemptKind, AttemptStatus, ProgressStatus
from ...core.errors import ApiError
from ...core.models import UserAccount
from ..models.personal import Attempt, AttemptAnswer, LessonProgress


def _now() -> datetime:
    return datetime.now(UTC)


def one_at_a_time(session: Session, key: str) -> None:
    """Serialise "find the open attempt or make one" for one student and one
    lesson or test: two requests at once (a double tap, a page that loads
    twice) would otherwise both find none and open two attempts. The lock
    ends with the transaction."""
    session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": key})


def _own_attempt(session: Session, user: UserAccount, attempt_id: int) -> Attempt:
    attempt = session.get(Attempt, attempt_id)
    if attempt is None or attempt.user_id != user.id:
        raise ApiError(404, "attempt_not_found", "Attempt not found.")
    return attempt


def _progress(session: Session, user_id: int, lesson_id: int, revision: int) -> LessonProgress:
    """The student's row for the lesson; a new one starts on ``revision`` (Д-61)."""
    row = session.get(LessonProgress, (user_id, lesson_id))
    if row is None:
        row = LessonProgress(user_id=user_id, lesson_id=lesson_id, status=ProgressStatus.NOT_STARTED,
                             lesson_revision=revision)
        session.add(row)
    return row


def start(session: Session, user: UserAccount, lesson_id: int) -> Attempt:
    found = published_lesson(session, lesson_id)
    if found is None:
        raise ApiError(404, "lesson_not_found", "Lesson not found.")
    lesson = found[0]
    from . import assignments
    from .progress import is_open  # local import: progress imports this package's models

    # A lesson the teacher set as homework is open even ahead of the course order.
    if not is_open(session, user, lesson.id) and not assignments.lesson_is_set(session, user, lesson.id):
        raise ApiError(403, "lesson_locked", "Finish the previous lesson first.")
    one_at_a_time(session, f"attempt:{user.id}:lesson:{lesson.id}")
    # Reopening the lesson (a reload, a second tab) resumes the open attempt
    # of the same revision instead of leaving empty ones behind.
    open_attempt = session.scalars(
        select(Attempt).where(
            Attempt.user_id == user.id, Attempt.lesson_id == lesson.id,
            Attempt.kind == AttemptKind.PRACTICE, Attempt.status == AttemptStatus.IN_PROGRESS,
            Attempt.lesson_revision == lesson.revision,
        ).order_by(Attempt.started_at.desc())
    ).first()
    if open_attempt is not None:
        return open_attempt
    attempt = Attempt(
        user_id=user.id, kind=AttemptKind.PRACTICE, status=AttemptStatus.IN_PROGRESS,
        lesson_id=lesson.id, lesson_revision=lesson.revision, started_at=_now(),
    )
    session.add(attempt)
    progress = _progress(session, user.id, lesson.id, lesson.revision)
    if progress.status == ProgressStatus.NOT_STARTED:
        progress.status = ProgressStatus.IN_PROGRESS
        progress.started_at = _now()
    assignments.lesson_event(session, user, lesson.id)
    session.flush()
    return attempt


def _feedback_text(verdict_feedback: dict[str, str] | None, user: UserAccount) -> str | None:
    if not verdict_feedback:
        return None
    return verdict_feedback.get(user.explain_lang) or verdict_feedback.get(user.fallback_lang)


def _result(row: AttemptAnswer, verdict: Verdict | None, user: UserAccount) -> dict[str, Any]:
    return {
        "answer_id": row.id,
        "is_correct": row.is_correct,
        "error_code": row.error_code,
        "feedback": _feedback_text(verdict.feedback, user) if verdict else None,
        "expected": verdict.expected if verdict else None,
    }


def answer(
    session: Session, user: UserAccount, attempt_id: int,
    client_token: uuid.UUID, exercise_id: int, given: dict, item_instance_id: uuid.UUID | None,
) -> dict[str, Any]:
    attempt = _own_attempt(session, user, attempt_id)

    existing = session.scalars(
        select(AttemptAnswer).where(
            AttemptAnswer.attempt_id == attempt.id, AttemptAnswer.client_token == client_token
        )
    ).first()
    if existing is not None:
        # Same request again (a lost response, a double tap): same result.
        return _result(existing, _safe_check(session, existing.exercise_id, existing.answer), user)

    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise ApiError(409, "attempt_closed", "This attempt is finished; answers are no longer accepted.")
    try:
        verdict = check(session, exercise_id, given)
    except UnknownExercise as exc:
        raise ApiError(404, "exercise_not_found", "Exercise not found.") from exc
    if verdict.lesson_id != attempt.lesson_id:
        raise ApiError(422, "exercise_not_in_lesson", "This exercise does not belong to the attempt's lesson.")
    if verdict.answer_mode != AnswerMode.CLIENT:
        raise ApiError(422, "not_a_practice_exercise", "Test questions are answered inside a quiz.")

    row = AttemptAnswer(
        attempt_id=attempt.id, client_token=client_token, item_instance_id=item_instance_id,
        exercise_id=verdict.exercise_id, lexeme_id=verdict.lexeme_id, verb_form_id=verdict.verb_form_id,
        grammar_code=verdict.grammar_code, error_code=verdict.error_code,
        is_correct=verdict.is_correct, answer=given, question_snapshot=verdict.snapshot,
        answered_at=_now(),
    )
    session.add(row)
    session.flush()
    return _result(row, verdict, user)


def _safe_check(session: Session, exercise_id: int | None, given: dict) -> Verdict | None:
    if exercise_id is None:
        return None
    try:
        return check(session, exercise_id, given)
    except UnknownExercise:
        return None


def finish(session: Session, user: UserAccount, attempt_id: int) -> dict[str, Any]:
    attempt = _own_attempt(session, user, attempt_id)
    answers = session.scalars(
        select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id).order_by(AttemptAnswer.answered_at, AttemptAnswer.id)
    ).all()
    # The first answer to each exercise counts: retrying until right is practice, not score.
    first: dict[int | None, bool] = {}
    for row in answers:
        first.setdefault(row.exercise_id, row.is_correct)
    total = len(first)
    correct = sum(first.values())
    score = round(100 * correct / total) if total else 100

    if attempt.status == AttemptStatus.IN_PROGRESS:
        attempt.status = AttemptStatus.SUBMITTED
        attempt.completed_at = _now()
        attempt.score = score
        if attempt.lesson_id is not None:
            progress = _progress(session, user.id, attempt.lesson_id, attempt.lesson_revision)
            # The result belongs to the revision it was earned on (Д-61).
            progress.lesson_revision = attempt.lesson_revision
            if progress.started_at is None:
                progress.started_at = attempt.started_at
            progress.status = ProgressStatus.COMPLETED
            progress.completed_at = attempt.completed_at
            progress.score = max(score, progress.score or 0)
            from . import assignments
            from .review_card import ReviewCardService

            # The lesson's words start coming back for review, and homework
            # asking for this lesson is done.
            ReviewCardService(session).add_words(user.id, bank.lesson_words(session, attempt.lesson_id))
            assignments.lesson_event(session, user, attempt.lesson_id, score, finished=True)
        session.flush()
    return {"attempt_id": attempt.id, "score": attempt.score, "correct": correct, "total": total}
