"""The course as a map: levels → topics → lessons as stations (ФТ-1, ФТ-11).

Only published topics and lessons are shown, in their explicit order. Which
station is open, done or locked is the learner subsystem's business: this
module says what the course contains, not what a student has done.
"""

from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...core.constants import LessonStatus, PublishStatus
from ..models.curriculum import Lesson, Level, Topic
from .. import schemas


def _explain(values: Mapping[str, str] | None, explain: str, fallback: str | None) -> str | None:
    if not values:
        return None
    return values.get(explain) or (values.get(fallback) if fallback else None)


def _title(values: Mapping[str, str], target: str) -> str:
    return values.get(target) or values["ru"]


def levels(session: Session, target: str, explain: str, fallback: str | None) -> schemas.LevelsResponse:
    counts = dict(
        session.execute(
            select(Lesson.topic_id, func.count())
            .where(Lesson.status == LessonStatus.PUBLISHED)
            .group_by(Lesson.topic_id)
        ).all()
    )
    topics_by_level: dict[str, list[schemas.TopicSummary]] = {}
    for topic in session.scalars(
        select(Topic).where(Topic.status == PublishStatus.PUBLISHED).order_by(Topic.position)
    ):
        if not counts.get(topic.id):
            continue
        topics_by_level.setdefault(topic.level_code, []).append(
            schemas.TopicSummary(
                id=topic.id, slug=topic.slug, position=topic.position,
                title=_title(topic.title, target),
                title_explain=_explain(topic.title, explain, fallback),
                lessons_count=counts[topic.id],
            )
        )
    result = [
        schemas.LevelSummary(
            code=level.code, position=level.position,
            title=_title(level.title, target),
            title_explain=_explain(level.title, explain, fallback),
            topics=topics_by_level.get(level.code, []),
        )
        for level in session.scalars(select(Level).order_by(Level.position))
        if level.code in topics_by_level
    ]
    return schemas.LevelsResponse(explain_lang=explain, levels=result)


def topic_map(
    session: Session, topic_id: int, target: str, explain: str, fallback: str | None
) -> schemas.TopicMap | None:
    topic = session.get(Topic, topic_id)
    if topic is None or topic.status != PublishStatus.PUBLISHED:
        return None
    lessons = session.scalars(
        select(Lesson)
        .where(Lesson.topic_id == topic.id, Lesson.status == LessonStatus.PUBLISHED)
        .order_by(Lesson.position)
    ).all()
    return schemas.TopicMap(
        id=topic.id, slug=topic.slug, level_code=topic.level_code, position=topic.position,
        title=_title(topic.title, target),
        title_explain=_explain(topic.title, explain, fallback),
        explain_lang=explain,
        lessons=[
            schemas.LessonStation(
                id=lesson.id, slug=lesson.slug, position=lesson.position,
                title=_title(lesson.title, target),
                title_explain=_explain(lesson.title, explain, fallback),
                objective_explain=_explain(lesson.objective, explain, fallback),
            )
            for lesson in lessons
        ],
    )
