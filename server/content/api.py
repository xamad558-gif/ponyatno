"""Public read routes of the content subsystem.

``/api/v2`` is the contract with pictures. ``/api/v1`` serves the same lesson
without ``scene`` items and ``locate`` exercises (ADR 0003).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Query, Response
from sqlalchemy.orm import Session

from ..core.auth import get_current_user, require_roles
from ..core.constants import SUPPORTED_LANGS
from ..core.db import get_session
from ..core.errors import ApiError
from ..core.models import UserAccount
from ..core.storage import MediaUrls, get_media_urls
from . import schemas
from .services import course_map, question_bank
from .services.lesson_read import LessonAssembler, Languages, published_lesson

MAX_BIGINT = 2**63 - 1
NO_FALLBACK = "none"

LessonId = Annotated[int, Path(ge=1, le=MAX_BIGINT)]

v1 = APIRouter(prefix="/api/v1/content", tags=["content v1"])
v2 = APIRouter(prefix="/api/v2/content", tags=["content v2"])


def _language(value: str) -> str:
    if value not in SUPPORTED_LANGS:
        raise ApiError(
            400,
            "unsupported_language",
            f"Language {value!r} is not supported.",
            {"supported": list(SUPPORTED_LANGS)},
        )
    return value


def _etag(lesson_id: int, revision: int, target: str, explain: str) -> str:
    return f'"l{lesson_id}-r{revision}-{target}-{explain}"'


def _not_modified(header: str | None, etag: str) -> bool:
    if not header:
        return False
    tags = [tag.strip().removeprefix("W/") for tag in header.split(",")]
    return "*" in tags or etag in tags


def _serve(
    lesson_id: int,
    user: UserAccount,
    session: Session,
    media: MediaUrls,
    response: Response,
    explain_lang: str | None,
    target_lang: str | None,
    fallback_lang: str | None,
    if_none_match: str | None,
) -> schemas.LessonResponse | Response:
    explain = _language(explain_lang or user.explain_lang)
    target = _language(target_lang or user.target_lang)
    if fallback_lang == NO_FALLBACK:
        fallback = None
    else:
        fallback = _language(fallback_lang or user.fallback_lang)

    found = published_lesson(session, lesson_id)
    if found is None:
        raise ApiError(404, "lesson_not_found", "Lesson not found.")
    lesson, topic, level = found

    etag = _etag(lesson.id, lesson.revision, target, explain)
    headers = {"ETag": etag, "Cache-Control": "private, max-age=0, must-revalidate"}
    if _not_modified(if_none_match, etag):
        return Response(status_code=304, headers=headers)
    response.headers.update(headers)

    langs = Languages(target=target, explain=explain, fallback=fallback)
    return LessonAssembler(session, langs, media).build(lesson, topic, level)


@v2.get("/lessons/{lesson_id}", response_model=schemas.LessonResponse)
def lesson_v2(
    lesson_id: LessonId,
    response: Response,
    explain_lang: Annotated[str | None, Query()] = None,
    target_lang: Annotated[str | None, Query()] = None,
    fallback_lang: Annotated[str | None, Query()] = None,
    if_none_match: Annotated[str | None, Header()] = None,
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
    media: MediaUrls = Depends(get_media_urls),
):
    return _serve(
        lesson_id, user, session, media, response,
        explain_lang, target_lang, fallback_lang, if_none_match,
    )


@v1.get("/lessons/{lesson_id}", response_model=schemas.LessonResponseV1)
def lesson_v1(
    lesson_id: LessonId,
    response: Response,
    explain_lang: Annotated[str | None, Query()] = None,
    target_lang: Annotated[str | None, Query()] = None,
    fallback_lang: Annotated[str | None, Query()] = None,
    if_none_match: Annotated[str | None, Header()] = None,
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
    media: MediaUrls = Depends(get_media_urls),
):
    result = _serve(
        lesson_id, user, session, media, response,
        explain_lang, target_lang, fallback_lang, if_none_match,
    )
    return result if isinstance(result, Response) else schemas.to_v1(result)


# --- course map -----------------------------------------------------------------

TopicId = Annotated[int, Path(ge=1, le=MAX_BIGINT)]


@v1.get("/levels", response_model=schemas.LevelsResponse)
def levels(
    explain_lang: Annotated[str | None, Query()] = None,
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Levels with their published topics, in course order."""
    explain = _language(explain_lang or user.explain_lang)
    return course_map.levels(session, user.target_lang, explain, user.fallback_lang)


@v1.get("/topics/{topic_id}", response_model=schemas.TopicMap)
def topic(
    topic_id: TopicId,
    explain_lang: Annotated[str | None, Query()] = None,
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """The topic map: its published lessons as stations, in order."""
    explain = _language(explain_lang or user.explain_lang)
    found = course_map.topic_map(session, topic_id, user.target_lang, explain, user.fallback_lang)
    if found is None:
        raise ApiError(404, "topic_not_found", "Topic not found.")
    return found


# --- question bank (teachers) ------------------------------------------------------

@v1.get("/bank", response_model=schemas.BankOverview)
def bank(
    user: UserAccount = Depends(require_roles("teacher")),
    session: Session = Depends(get_session),
):
    """Published lessons and grammar topics a teacher can set work from:
    how many test questions and words each one has."""
    return question_bank.overview(session, user.explain_lang, user.fallback_lang)
