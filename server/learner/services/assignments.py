"""Homework a teacher sets for a group (ФТ-8, ПР-1).

Three kinds, one table (``assignment``):
    lesson — do (or redo) a published lesson; done when the student finishes
             it after the assignment was set.
    quiz   — a test drawn from the question bank by grammar topic or by
             lesson, frozen when it is set (see :mod:`quizzes`).
    list   — a lesson's words to review; they become the student's review
             cards, due at once (cards that already exist are brought
             forward), and the work is done once each word has been reviewed.

Each recipient gets an ``assignment_user`` row. A student sees only work set
for them in groups they still belong to; a teacher only work in their own
groups — anything else answers 404.
"""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...content.services import question_bank as bank
from ...content.services.lesson_read import published_lesson
from ...core.constants import AttemptKind
from ...core.errors import ApiError
from ...core.models import UserAccount
from ..models.assessment import Quiz, QuizQuestion
from ..models.personal import Attempt, ReviewCard
from ..models.workspace import (
    Assignment, AssignmentUser, GroupMember, LearningList, ListItem, StudyGroup,
)
from .groups import _own_group
from .review_card import ReviewCardService

ASSIGNED, STARTED, COMPLETED = "assigned", "started", "completed"


def _now() -> datetime:
    return datetime.now(UTC)


def _members(session: Session, group_id: int) -> list[int]:
    return list(session.scalars(
        select(GroupMember.user_id).where(GroupMember.study_group_id == group_id, GroupMember.status == "active")
    ))


def _quiz(session: Session, teacher: UserAccount, group: StudyGroup, title: str,
          grammar_code: str | None, lesson_id: int | None, count: int, seed: int) -> Quiz:
    try:
        questions = bank.pick(session, grammar_code=grammar_code, lesson_id=lesson_id, count=count, seed=seed)
    except bank.EmptyBank as exc:
        raise ApiError(422, "bank_empty", "No test questions for this topic yet.") from exc
    quiz = Quiz(author_id=teacher.id, study_group_id=group.id, title=title, grammar_code=grammar_code,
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
    return quiz


def _word_list(session: Session, teacher: UserAccount, group: StudyGroup, title: str, lesson_id: int) -> LearningList:
    words = bank.lesson_words(session, lesson_id)
    if not words:
        raise ApiError(422, "no_words", "This lesson has no words to review.")
    learning_list = LearningList(owner_user_id=teacher.id, study_group_id=group.id, title=title, kind="mixed")
    learning_list.items = [ListItem(lexeme_id=w, position=i) for i, w in enumerate(words, start=1)]
    session.add(learning_list)
    session.flush()
    return learning_list


def create(session: Session, teacher: UserAccount, group_id: int, data: Any) -> dict[str, Any]:
    group = _own_group(session, teacher, group_id)
    members = _members(session, group.id)
    recipients = [m for m in members if not data.student_ids or m in set(data.student_ids)]
    if not recipients:
        raise ApiError(422, "no_students", "Nobody in the group would receive this.")
    if data.lesson_id and published_lesson(session, data.lesson_id) is None:
        raise ApiError(404, "lesson_not_found", "Lesson not found.")

    now = _now()
    source = bank.title_of(session, grammar_code=data.grammar_code, lesson_id=data.lesson_id)
    if data.type == "quiz" and data.grammar_code and source is None:
        raise ApiError(404, "grammar_not_found", "Grammar topic not found.")
    default = {"lesson": source, "quiz": f"Тест: {source}", "list": f"Слова: {source}"}[data.type]
    title = (data.title or "").strip() or default
    assignment = Assignment(study_group_id=group.id, teacher_id=teacher.id, assignment_type=data.type,
                            title=title, description=(data.description or None), created_at=now,
                            due_at=now + timedelta(days=data.due_days) if data.due_days else None)
    if data.type == "lesson":
        assignment.lesson_id = data.lesson_id
    elif data.type == "quiz":
        seed = data.seed if data.seed is not None else random.SystemRandom().randrange(1, 2**31)
        assignment.quiz_id = _quiz(session, teacher, group, title, data.grammar_code,
                                   None if data.grammar_code else data.lesson_id, data.count, seed).id
    else:
        learning_list = _word_list(session, teacher, group, title, data.lesson_id)
        assignment.learning_list_id = learning_list.id
        cards = ReviewCardService(session)
        words = [item.lexeme_id for item in learning_list.items]
        for user_id in recipients:
            cards.add_words(user_id, words)
            # A word met earlier may be scheduled days ahead: the homework is today.
            cards.due_now(user_id, words)
    assignment.recipients = [AssignmentUser(user_id=u, status=ASSIGNED, created_at=now) for u in recipients]
    session.add(assignment)
    session.flush()
    return _teacher_view(session, assignment)


def _teacher_view(session: Session, a: Assignment) -> dict[str, Any]:
    users = {u.id: u for u in session.scalars(
        select(UserAccount).where(UserAccount.id.in_([r.user_id for r in a.recipients]))
    )}
    active = set(_members(session, a.study_group_id))
    tries = _tries(session, a)
    students = sorted(
        ({"id": r.user_id, "name": users[r.user_id].full_name, "status": r.status, "score": r.score,
          "completed_at": r.completed_at, **tries.get(r.user_id, {"attempts": 0, "best_score": None})}
         for r in a.recipients if r.user_id in active),
        key=lambda s: s["name"],
    )
    return {
        "id": a.id, "type": a.assignment_type, "title": a.title, "description": a.description,
        "created_at": a.created_at, "due_at": a.due_at, "lesson_id": a.lesson_id,
        "question_count": session.get(Quiz, a.quiz_id).question_count if a.quiz_id else None,
        "word_count": len(session.get(LearningList, a.learning_list_id).items) if a.learning_list_id else None,
        "done": sum(s["status"] == COMPLETED for s in students), "total": len(students), "students": students,
    }


def _tries(session: Session, a: Assignment) -> dict[int, dict[str, Any]]:
    """Per student, since the work was set: how many tries and the best score.

    A lesson counts its practice runs, a test its sittings, a word list the
    reviews of its words, and names the words the student has not recalled
    yet: their last answer since the work was set was "forgot".
    """
    users = [r.user_id for r in a.recipients]
    if a.assignment_type == "list":
        words = [i.lexeme_id for i in session.get(LearningList, a.learning_list_id).items]
        cards = session.execute(
            select(ReviewCard.user_id, ReviewCard.lexeme_id, ReviewCard.repetitions).where(
                ReviewCard.user_id.in_(users), ReviewCard.lexeme_id.in_(words),
                ReviewCard.last_reviewed_at >= a.created_at,
            )
        ).all()
        # SM-2 sets repetitions to 0 only on "again", so a reviewed card at 0
        # is a word the student forgot the last time they saw it.
        forgotten_ids = {lexeme for _, lexeme, reps in cards if reps == 0}
        shown = bank.words(session, sorted(forgotten_ids), "ru", None) if forgotten_ids else {}
        order = {w: i for i, w in enumerate(words)}
        out: dict[int, dict[str, Any]] = {}
        for user, lexeme, reps in cards:
            entry = out.setdefault(user, {"attempts": 0, "best_score": None, "forgotten": []})
            entry["attempts"] += 1
            if reps == 0:
                entry["forgotten"].append(lexeme)
        for entry in out.values():
            entry["forgotten"] = [shown[w]["stressed"] for w in sorted(entry["forgotten"], key=order.get) if w in shown]
        return out
    which = (Attempt.lesson_id == a.lesson_id) & (Attempt.kind == AttemptKind.PRACTICE) if a.assignment_type == "lesson"         else (Attempt.quiz_id == a.quiz_id) & (Attempt.kind == AttemptKind.QUIZ)
    rows = session.execute(
        select(Attempt.user_id, func.count(), func.max(Attempt.score))
        .where(Attempt.user_id.in_(users), which, Attempt.started_at >= a.created_at)
        .group_by(Attempt.user_id)
    ).all()
    return {u: {"attempts": n, "best_score": best} for u, n, best in rows}


def delete(session: Session, teacher: UserAccount, group_id: int, assignment_id: int) -> None:
    """Withdraw homework. What students already did stays theirs: their
    attempts, answers and review cards are kept; only the task disappears."""
    group = _own_group(session, teacher, group_id)
    assignment = session.get(Assignment, assignment_id)
    if assignment is None or assignment.study_group_id != group.id:
        raise ApiError(404, "assignment_not_found", "Assignment not found.")
    session.delete(assignment)
    session.flush()


def list_for_teacher(session: Session, teacher: UserAccount, group_id: int) -> list[dict[str, Any]]:
    group = _own_group(session, teacher, group_id)
    rows = session.scalars(
        select(Assignment).where(Assignment.study_group_id == group.id).order_by(Assignment.created_at.desc(), Assignment.id.desc())
    ).all()
    return [_teacher_view(session, a) for a in rows]


def _visible(session: Session, student: UserAccount):
    """(assignment, recipient row, group) for work set for the student in groups they are still in."""
    return session.execute(
        select(Assignment, AssignmentUser, StudyGroup)
        .join(AssignmentUser, AssignmentUser.assignment_id == Assignment.id)
        .join(StudyGroup, StudyGroup.id == Assignment.study_group_id)
        .join(GroupMember, (GroupMember.study_group_id == StudyGroup.id) & (GroupMember.user_id == student.id))
        .where(AssignmentUser.user_id == student.id, GroupMember.status == "active", StudyGroup.is_active)
    ).all()


def for_student(session: Session, student: UserAccount, assignment_id: int) -> tuple[Assignment, AssignmentUser]:
    for a, row, _ in _visible(session, student):
        if a.id == assignment_id:
            return a, row
    raise ApiError(404, "assignment_not_found", "Assignment not found.")


def list_for_student(session: Session, student: UserAccount) -> list[dict[str, Any]]:
    now = _now()
    items = []
    for a, row, group in _visible(session, student):
        items.append({
            "id": a.id, "type": a.assignment_type, "title": a.title, "description": a.description,
            "group": group.name, "created_at": a.created_at, "due_at": a.due_at, "lesson_id": a.lesson_id,
            "status": row.status, "score": row.score, "completed_at": row.completed_at,
            "overdue": bool(a.due_at and a.due_at < now and row.status != COMPLETED),
        })
    far = datetime.max.replace(tzinfo=UTC)
    items.sort(key=lambda i: (i["status"] == COMPLETED, i["due_at"] or far, -i["id"]))
    return items


def mark_started(row: AssignmentUser) -> None:
    if row.status == ASSIGNED:
        row.status = STARTED
        row.started_at = _now()


def complete(row: AssignmentUser, score: int | None) -> None:
    if row.status != COMPLETED:
        row.status = COMPLETED
        row.started_at = row.started_at or _now()
        row.completed_at = _now()
        row.score = score


def lesson_event(session: Session, student: UserAccount, lesson_id: int, score: int | None = None,
                 finished: bool = False) -> None:
    """A lesson was started or finished: move the matching lesson assignments on."""
    for a, row, _ in _visible(session, student):
        if a.assignment_type == "lesson" and a.lesson_id == lesson_id and row.status != COMPLETED:
            if finished:
                complete(row, score)
            else:
                mark_started(row)
        elif a.assignment_type == "lesson" and a.lesson_id == lesson_id and finished and score is not None:
            # Redoing a done lesson can only raise the recorded score.
            row.score = max(row.score or 0, score)


def words_reviewed(session: Session, student: UserAccount) -> None:
    """After a review: a word list is done once each of its words was reviewed since it was set."""
    for a, row, _ in _visible(session, student):
        if a.assignment_type != "list" or row.status == COMPLETED:
            continue
        words = [i.lexeme_id for i in session.get(LearningList, a.learning_list_id).items]
        reviewed = set(session.scalars(
            select(ReviewCard.lexeme_id).where(
                ReviewCard.user_id == student.id, ReviewCard.lexeme_id.in_(words),
                ReviewCard.last_reviewed_at >= a.created_at,
            )
        ))
        if reviewed:
            mark_started(row)
        if reviewed >= set(words):
            complete(row, None)


def lesson_is_set(session: Session, student: UserAccount, lesson_id: int) -> bool:
    return any(a.assignment_type == "lesson" and a.lesson_id == lesson_id for a, _, _ in _visible(session, student))
