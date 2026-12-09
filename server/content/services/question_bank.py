"""The question bank: published exercises a teacher can build a test from.

A test is a frozen copy. :func:`pick` returns questions as snapshots — what
the student sees, what grading needs, and the right answer — so the learner
subsystem can store them in ``quiz_question`` and grade against the copy, not
against an exercise edited after the test was made (:func:`grade_frozen`).

Only kinds that work without media go into a test for now: ``listen`` needs
recorded audio and ``locate`` a picture, which come later. A question that
leans on a picture in its lesson (a dialogue question: «Кто там?» has a
different answer in each lesson) keeps that picture in its copy; without it
the question cannot be answered outside the lesson.

The learner subsystem reads lessons, words and exercises only through this
module and :mod:`grading`, never through content tables directly.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...core.constants import LessonStatus, PublishStatus
from ...core.storage import MediaUrls, image_asset_id
from ..models.curriculum import Lesson, LessonItem, Level, Topic
from ..models.lexical import Lexeme
from ..models.material import Exercise, GrammarRule
from ..models.media import MediaAsset
from .grading import grade

BANK_KINDS = ("mcq", "fill_blank")
TARGET = "ru"


class EmptyBank(Exception):
    """No published exercise matches the filter."""


@dataclass(frozen=True)
class Question:
    exercise_id: int
    kind: str
    grammar_code: str | None
    lexeme_id: int | None
    verb_form_id: int | None
    # What the student is shown, every explanation language kept, so the
    # copy serves a student who switches language later.
    prompt: dict[str, Any]
    # What grading needs besides the answer: options with their feedback,
    # per-blank feedback. Never sent to the student.
    grading: dict[str, Any]
    correct: dict[str, Any]


def _pick_lang(values: Mapping[str, str] | None, explain: str, fallback: str | None) -> str | None:
    if not values:
        return None
    return values.get(explain) or (values.get(fallback) if fallback else None)


def _published_exercises():
    return (
        select(Exercise)
        .join(Lesson, Exercise.lesson_id == Lesson.id)
        .join(Topic, Lesson.topic_id == Topic.id)
        .where(
            Exercise.status == PublishStatus.PUBLISHED,
            Exercise.kind.in_(BANK_KINDS),
            Lesson.status == LessonStatus.PUBLISHED,
            Topic.status == PublishStatus.PUBLISHED,
        )
    )


def version(session: Session) -> str:
    """Which state of the bank a test is drawn from (Д-51, ``quiz.content_version``).

    A hash of the published exercises the bank offers and when each last
    changed: the same seed on the same version gives the same questions."""
    rows = session.execute(
        _published_exercises().with_only_columns(Exercise.id, Exercise.updated_at).order_by(Exercise.id)
    ).all()
    digest = hashlib.sha256("".join(f"{i}:{t.isoformat()};" for i, t in rows).encode()).hexdigest()
    return f"bank-{len(rows)}-{digest[:16]}"


def _image(asset: MediaAsset | None) -> dict[str, Any] | None:
    if asset is None:
        return None
    return {"id": asset.id, "key": asset.storage_key, "width": asset.width, "height": asset.height,
            "alt": asset.alt}


def snapshot(exercise: Exercise, image: MediaAsset | None = None) -> Question:
    payload = exercise.payload or {}
    options = payload.get("options", [])
    return Question(
        exercise_id=exercise.id,
        kind=exercise.kind,
        grammar_code=exercise.grammar_code,
        lexeme_id=exercise.lexeme_id,
        verb_form_id=exercise.verb_form_id,
        prompt={
            "kind": exercise.kind,
            "prompt_target": exercise.prompt_target,
            "prompt_explain": exercise.prompt_explain,
            "options": [{"id": o.get("id"), "text": o.get("text"), "text_explain": o.get("text_explain")}
                        for o in options],
            "text": payload.get("text"),
            "blanks": payload.get("blanks"),
            "image": _image(image),
        },
        grading={"options": options, "feedback": payload.get("feedback")},
        correct=exercise.correct,
    )


def pick(
    session: Session,
    *,
    count: int,
    seed: int,
    grammar_code: str | None = None,
    lesson_id: int | None = None,
    topic_id: int | None = None,
) -> list[Question]:
    """Up to ``count`` questions, the same ones for the same seed and bank.

    ``topic_id`` draws from every lesson of a unit: the unit test (ФТ-12)."""
    query = _published_exercises()
    if topic_id:
        query = query.where(Lesson.topic_id == topic_id)
    if grammar_code:
        query = query.where(Exercise.grammar_code == grammar_code)
    if lesson_id:
        query = query.where(Exercise.lesson_id == lesson_id)
    exercises = session.execute(query.order_by(Exercise.id)).scalars().all()
    if not exercises:
        raise EmptyBank()
    draw = random.Random(seed)
    chosen = draw.sample(list(exercises), min(count, len(exercises)))
    image_ids = {e.image_id for e in chosen if e.image_id}
    images = {}
    if image_ids:
        images = {a.id: a for a in session.scalars(select(MediaAsset).where(MediaAsset.id.in_(image_ids)))}
    return [_shuffled(snapshot(e, images.get(e.image_id)), draw) for e in chosen]


def _shuffled(question: Question, draw: random.Random) -> Question:
    """The options in a new order for this paper. In authored exercises the
    right answer is often listed first; a test must not be passable by always
    taking the first option. Ids stay, so grading is unchanged."""
    options = list(question.prompt.get("options") or [])
    if len(options) < 2:
        return question
    draw.shuffle(options)
    return replace(question, prompt={**question.prompt, "options": options})


def grade_frozen(grading: dict, correct: dict, answer: dict) -> tuple[bool, str | None, dict[str, str] | None]:
    return grade(correct, grading or {}, answer)


def localize(prompt: dict[str, Any], explain: str, fallback: str | None) -> dict[str, Any]:
    """A frozen prompt in the student's explanation language."""
    return {
        "kind": prompt.get("kind"),
        "prompt_target": prompt.get("prompt_target"),
        "prompt_explain": _pick_lang(prompt.get("prompt_explain"), explain, fallback),
        "options": [
            {"id": o["id"], "text_target": o.get("text"),
             "text_explain": _pick_lang(o.get("text_explain"), explain, fallback)}
            for o in prompt.get("options") or []
        ],
        "text": prompt.get("text"),
        "blanks": prompt.get("blanks"),
        "image": _localized_image(prompt.get("image"), explain, fallback),
    }


class _StorageSettings(BaseSettings):
    """Only what a picture URL needs. The full Settings also demands the
    database and the token secret, which a caller of ``localize`` may not have
    in its environment (the tests pass them through a dependency)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    s3_endpoint: str | None = None
    s3_bucket: str = "ponyatno"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None


def _localized_image(image: dict[str, Any] | None, explain: str, fallback: str | None) -> dict[str, Any] | None:
    """The picture of a frozen question. The URL is made now, not frozen: a
    presigned URL expires, the stored key does not."""
    if not image:
        return None
    asset_id = image_asset_id(image["id"])
    return {
        "asset_id": asset_id,
        "url": MediaUrls(_StorageSettings()).url(image["key"], asset_id),
        "width": image.get("width"),
        "height": image.get("height"),
        "alt_explain": _pick_lang(image.get("alt"), explain, fallback),
    }


def feedback_text(texts: Mapping[str, str] | None, explain: str, fallback: str | None) -> str | None:
    return _pick_lang(texts, explain, fallback)


def overview(session: Session, explain: str, fallback: str | None) -> dict[str, Any]:
    """What a teacher can build an assignment from: lessons and grammar topics."""
    counts = dict(session.execute(
        _published_exercises().with_only_columns(Exercise.lesson_id, func.count())
        .group_by(Exercise.lesson_id)
    ).all())
    by_code = dict(session.execute(
        _published_exercises().with_only_columns(Exercise.grammar_code, func.count())
        .where(Exercise.grammar_code.is_not(None)).group_by(Exercise.grammar_code)
    ).all())
    words = dict(session.execute(
        select(LessonItem.lesson_id, func.count())
        .where(LessonItem.item_type.in_(("vocabulary", "verb")))
        .group_by(LessonItem.lesson_id)
    ).all())
    lessons = session.execute(
        select(Lesson, Topic)
        .join(Topic, Lesson.topic_id == Topic.id)
        .join(Level, Topic.level_code == Level.code)
        .where(Lesson.status == LessonStatus.PUBLISHED, Topic.status == PublishStatus.PUBLISHED)
        # Course order: topic positions restart in every level.
        .order_by(Level.position, Topic.position, Lesson.position)
    ).all()
    rules = session.execute(
        select(GrammarRule).where(GrammarRule.code.in_(by_code)).order_by(GrammarRule.position)
    ).scalars().all()
    return {
        "lessons": [
            {"id": lesson.id, "title": lesson.title.get(TARGET) or lesson.title["ru"],
             "title_explain": _pick_lang(lesson.title, explain, fallback),
             "topic": topic.title.get(TARGET) or topic.title["ru"], "level": topic.level_code,
             "questions": counts.get(lesson.id, 0), "words": words.get(lesson.id, 0)}
            for lesson, topic in lessons
        ],
        "grammar": [
            {"code": rule.code, "title": rule.title.get(TARGET) or rule.title["ru"],
             "title_explain": _pick_lang(rule.title, explain, fallback),
             "level": rule.level_code, "questions": by_code[rule.code]}
            for rule in rules
        ],
    }


def lesson_words(session: Session, lesson_id: int) -> list[int]:
    """The Russian words a published lesson teaches, in lesson order."""
    return list(session.execute(
        select(LessonItem.lexeme_id)
        .join(Lesson, LessonItem.lesson_id == Lesson.id)
        .join(Lexeme, LessonItem.lexeme_id == Lexeme.id)
        .where(
            LessonItem.lesson_id == lesson_id,
            LessonItem.item_type.in_(("vocabulary", "verb")),
            Lesson.status == LessonStatus.PUBLISHED,
            Lexeme.lang == TARGET,
        )
        .order_by(LessonItem.position)
    ).scalars().all())


def words(session: Session, lexeme_ids: list[int], explain: str, fallback: str | None) -> dict[int, dict[str, Any]]:
    """Russian words with their meaning in the student's language, for review cards."""
    if not lexeme_ids:
        return {}
    russian = session.execute(select(Lexeme).where(Lexeme.id.in_(lexeme_ids))).scalars().all()
    concepts = {w.concept_id for w in russian}
    langs = [lang for lang in (explain, fallback) if lang]
    meanings: dict[tuple[int, str], list[str]] = {}
    for w in session.execute(
        select(Lexeme).where(Lexeme.concept_id.in_(concepts), Lexeme.lang.in_(langs)).order_by(Lexeme.id)
    ).scalars():
        meanings.setdefault((w.concept_id, w.lang), []).append(w.form)
    result = {}
    for w in russian:
        lang = explain if (w.concept_id, explain) in meanings else fallback
        result[w.id] = {
            "form": w.form,
            "stressed": w.stressed_form or w.form,
            "pos": w.pos,
            "lang": w.lang,
            "meaning": ", ".join(meanings.get((w.concept_id, lang), [])) or None,
        }
    return result


def is_russian_word(session: Session, lexeme_id: int) -> bool:
    return session.execute(
        select(Lexeme.id).where(Lexeme.id == lexeme_id, Lexeme.lang == TARGET)
    ).first() is not None


def title_of(session: Session, *, grammar_code: str | None = None, lesson_id: int | None = None) -> str | None:
    """The Russian name of a grammar topic or a published lesson, for titling work."""
    if grammar_code:
        rule = session.execute(select(GrammarRule).where(GrammarRule.code == grammar_code)).scalars().first()
        return (rule.title.get(TARGET) or rule.title["ru"]) if rule else None
    if lesson_id:
        lesson = session.execute(
            select(Lesson).where(Lesson.id == lesson_id, Lesson.status == LessonStatus.PUBLISHED)
        ).scalars().first()
        return (lesson.title.get(TARGET) or lesson.title["ru"]) if lesson else None
    return None


def questions_per_unit(session: Session) -> dict[int, int]:
    """How many test questions each published unit has. A unit with none has no unit test."""
    return dict(session.execute(
        _published_exercises().with_only_columns(Lesson.topic_id, func.count()).group_by(Lesson.topic_id)
    ).all())


def unit_title(session: Session, topic_id: int) -> str | None:
    topic = session.execute(
        select(Topic).where(Topic.id == topic_id, Topic.status == PublishStatus.PUBLISHED)
    ).scalars().first()
    return (topic.title.get(TARGET) or topic.title["ru"]) if topic else None
