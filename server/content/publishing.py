"""Publishing lessons: the administrator lists them, withdraws and publishes (ФТ-10, Д-52).

``/api/v1/admin/content``. Lesson text is still written as files and loaded by
the importer; what an administrator decides here is whether students see a
lesson. A published lesson is withdrawn, never deleted: students' attempts,
progress and review cards keep pointing at it, and it can be published again.

    published --withdraw--> withdrawn --publish--> published
    draft / review --publish--> published   (only a lesson that has steps)

Publishing writes a ``content_review`` row: who approved which revision.

The course order and the question bank read published lessons only, so a
withdrawn lesson leaves the map at once and the next one opens after the
lesson before it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Path, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.auth import require_roles
from ..core.constants import LessonStatus, ReviewDecision
from ..core.db import get_session
from ..core.errors import ApiError
from ..core.models import UserAccount
from .models.curriculum import Lesson, LessonItem, Level, Topic
from .models.workflow import ContentReview
from .upload import upload

admin_content = APIRouter(prefix="/api/v1/admin/content", tags=["admin content"])
only_admin = require_roles("admin")

LessonId = Annotated[int, Path(ge=1, le=2**63 - 1)]


class AdminLesson(BaseModel):
    id: int
    slug: str
    position: int
    title: str
    title_explain: str | None
    level: str
    topic_id: int
    topic: str
    status: str
    revision: int
    items: int
    published_at: datetime | None
    withdrawn_at: datetime | None


class AdminLessonList(BaseModel):
    total: int
    published: int
    withdrawn: int
    items: list[AdminLesson]


def _explain(values: dict | None, lang: str) -> str | None:
    return (values or {}).get(lang)


def _row(lesson: Lesson, topic: Topic, level: Level, items: int, lang: str) -> AdminLesson:
    return AdminLesson(
        id=lesson.id, slug=lesson.slug, position=lesson.position,
        title=lesson.title["ru"], title_explain=_explain(lesson.title, lang),
        level=level.code, topic_id=topic.id, topic=topic.title["ru"],
        status=lesson.status, revision=lesson.revision, items=items,
        published_at=lesson.published_at, withdrawn_at=lesson.withdrawn_at,
    )


def _counts(session: Session) -> dict[int, int]:
    return dict(session.execute(
        select(LessonItem.lesson_id, func.count()).group_by(LessonItem.lesson_id)
    ).all())


def _one(session: Session, lesson_id: int, lang: str) -> AdminLesson:
    found = session.execute(
        select(Lesson, Topic, Level)
        .join(Topic, Topic.id == Lesson.topic_id)
        .join(Level, Level.code == Topic.level_code)
        .where(Lesson.id == lesson_id)
    ).one()
    return _row(*found, _counts(session).get(lesson_id, 0), lang)


def list_lessons(session: Session, lang: str) -> AdminLessonList:
    counts = _counts(session)
    rows = session.execute(
        select(Lesson, Topic, Level)
        .join(Topic, Topic.id == Lesson.topic_id)
        .join(Level, Level.code == Topic.level_code)
        .order_by(Level.position, Topic.position, Lesson.position)
    ).all()
    items = [_row(lesson, topic, level, counts.get(lesson.id, 0), lang) for lesson, topic, level in rows]
    return AdminLessonList(
        total=len(items),
        published=sum(i.status == LessonStatus.PUBLISHED for i in items),
        withdrawn=sum(i.status == LessonStatus.WITHDRAWN for i in items),
        items=items,
    )


def _lesson(session: Session, lesson_id: int) -> Lesson:
    lesson = session.get(Lesson, lesson_id, with_for_update=True)
    if lesson is None:
        raise ApiError(404, "lesson_not_found", "Lesson not found.")
    return lesson


def withdraw(session: Session, lesson_id: int) -> Lesson:
    lesson = _lesson(session, lesson_id)
    if lesson.status != LessonStatus.PUBLISHED:
        raise ApiError(409, "lesson_not_published", "Only a published lesson can be withdrawn.",
                       {"status": lesson.status})
    lesson.status = LessonStatus.WITHDRAWN
    lesson.withdrawn_at = datetime.now(UTC)
    session.flush()
    return lesson


def publish(session: Session, lesson_id: int, by: UserAccount) -> Lesson:
    lesson = _lesson(session, lesson_id)
    if lesson.status == LessonStatus.PUBLISHED:
        raise ApiError(409, "lesson_already_published", "The lesson is already published.")
    has_items = session.scalar(select(func.count()).where(LessonItem.lesson_id == lesson.id))
    if not has_items:
        raise ApiError(409, "lesson_empty", "A lesson without steps cannot be published.")
    lesson.status = LessonStatus.PUBLISHED
    # A lesson that comes back keeps the date it was first published.
    lesson.published_at = lesson.published_at or datetime.now(UTC)
    lesson.withdrawn_at = None
    # Who let which revision out (ПП-4): the same record a reviewer leaves.
    session.add(ContentReview(lesson_id=lesson.id, reviewer_id=by.id, revision=lesson.revision,
                              decision=ReviewDecision.APPROVED))
    session.flush()
    return lesson


@admin_content.get("/lessons", response_model=AdminLessonList)
def lessons(me: UserAccount = Depends(only_admin), session: Session = Depends(get_session)):
    return list_lessons(session, me.ui_lang)


@admin_content.post("/lessons/{lesson_id}/withdraw", response_model=AdminLesson)
def withdraw_lesson(lesson_id: LessonId, me: UserAccount = Depends(only_admin),
                    session: Session = Depends(get_session)):
    withdraw(session, lesson_id)
    session.commit()
    return _one(session, lesson_id, me.ui_lang)


@admin_content.post("/lessons/{lesson_id}/publish", response_model=AdminLesson)
def publish_lesson(lesson_id: LessonId, me: UserAccount = Depends(only_admin),
                   session: Session = Depends(get_session)):
    publish(session, lesson_id, me)
    session.commit()
    return _one(session, lesson_id, me.ui_lang)


class UploadResult(BaseModel):
    ok: bool
    action: str
    slug: str | None
    title: str | None
    level: str | None
    topic: str | None
    revision: int | None
    current_revision: int | None
    current_status: str | None
    steps: int
    exercises: int
    words: int
    lesson_id: int | None
    errors: list[str]


@admin_content.post("/lessons/upload", response_model=UploadResult)
def upload_lesson(
    doc: Annotated[Any, Body()],
    apply: Annotated[bool, Query()] = False,
    me: UserAccount = Depends(only_admin),
    session: Session = Depends(get_session),
):
    """Check a lesson file (``apply=false``) or load it (``apply=true``).

    A file that does not hold is answered 200 with ``ok: false`` and the
    reasons: the check itself succeeded. Nothing is written unless the file
    holds and ``apply`` is true.
    """
    report = upload(session, doc, me, apply=apply)
    if apply and report.ok:
        session.commit()
    else:
        session.rollback()
    return UploadResult(**asdict(report))
