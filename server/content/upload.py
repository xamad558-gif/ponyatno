"""A lesson file uploaded from the administration (ФТ-10, Д-60).

The administrator sends a lesson in the ``rki-lesson/1`` format, the same file
the importer loads at start-up. It is first tried inside a savepoint that is
always rolled back: the importer and the database constraints decide whether
the file is sound, and the administrator sees why it is not. Only then is it
imported for real.

    a new lesson                          → imported as a draft, published from the list
    a draft, with a higher revision       → rebuilt, stays a draft
    a published lesson, higher revision   → rebuilt in place, students start the new revision
    the same or a lower revision          → nothing changes (raise ``lesson.revision``)
    a withdrawn lesson                    → nothing changes (publish it first)

Pictures and recordings are not uploaded here: a file may only name ones that
are already in the media folder, so a lesson never points at a missing file.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from ..core.constants import LessonStatus
from ..core.models import UserAccount
from .importers.rki_lesson import FORMAT, LessonFileError, RkiLessonImporter
from .media import media_path
from .models.curriculum import Lesson, Topic

REQUIRED = ("slug", "title", "level", "topic", "position", "explain_langs")


@dataclass
class UploadReport:
    ok: bool
    action: str                       # create | revise | unchanged | invalid
    slug: str | None = None
    title: str | None = None
    level: str | None = None
    topic: str | None = None
    revision: int | None = None
    current_revision: int | None = None
    current_status: str | None = None
    steps: int = 0
    exercises: int = 0
    words: int = 0
    lesson_id: int | None = None
    errors: list[str] = field(default_factory=list)


def _media_keys(doc: dict) -> set[str]:
    keys: set[str] = set()
    for entry in doc.get("concepts", []):
        if entry.get("image"):
            keys.add(entry["image"]["file"])
        if isinstance(entry.get("ru"), dict) and entry["ru"].get("audio"):
            keys.add(entry["ru"]["audio"])
    for entry in doc.get("sentences", []):
        if isinstance(entry.get("ru"), dict) and entry["ru"].get("audio"):
            keys.add(entry["ru"]["audio"])
    for entry in doc.get("dialogues", []) + doc.get("exercises", []):
        if entry.get("image"):
            keys.add(entry["image"]["file"])
    for entry in doc.get("exercises", []):
        for row in (entry.get("payload") or {}).get("rows", []):
            if row.get("image"):
                keys.add(row["image"]["file"])
    for scene in doc.get("scenes", []):
        keys.add(scene["image"]["file"])
    return keys


def _shape(doc: object) -> list[str]:
    """What the importer needs before it can even start."""
    if not isinstance(doc, dict):
        return ["the file must hold one JSON object"]
    errors = []
    if doc.get("format") != FORMAT:
        errors.append(f"format must be {FORMAT!r}")
    meta = doc.get("lesson")
    if not isinstance(meta, dict):
        return errors + ["the 'lesson' block is missing"]
    errors += [f"lesson.{name} is missing" for name in REQUIRED if name not in meta]
    if not isinstance(meta.get("title"), dict) or not meta["title"].get("ru"):
        errors.append("lesson.title.ru is missing")
    if not isinstance(meta.get("topic"), dict) or "slug" not in meta["topic"]:
        errors.append("lesson.topic.slug is missing")
    if not isinstance(meta.get("revision", 1), int) or meta.get("revision", 1) < 1:
        errors.append("lesson.revision must be a whole number from 1")
    if not doc.get("items"):
        errors.append("the lesson has no items")
    return errors


def _describe(doc: dict) -> UploadReport:
    meta = doc["lesson"]
    return UploadReport(
        ok=False, action="invalid", slug=meta["slug"], title=meta["title"]["ru"],
        level=meta["level"], topic=meta["topic"]["slug"], revision=meta.get("revision", 1),
        steps=len([i for i in doc["items"] if i.get("step") != 8]),
        exercises=len(doc.get("exercises", [])), words=len(doc.get("concepts", [])),
    )


def _existing(session: Session, doc: dict) -> Lesson | None:
    meta = doc["lesson"]
    return session.scalars(
        select(Lesson).join(Topic, Topic.id == Lesson.topic_id)
        .where(Topic.level_code == meta["level"], Topic.slug == meta["topic"]["slug"],
               Lesson.slug == meta["slug"])
    ).first()


def _import(session: Session, doc: dict, author: UserAccount, found: Lesson | None) -> int:
    revision = doc["lesson"].get("revision", 1)
    # The importer rebuilds published lessons only; a draft being corrected is
    # opened the same way for the time of the import and closed again.
    reopened = found is not None and found.status == LessonStatus.DRAFT and revision > found.revision
    if reopened:
        found.status, found.published_at = LessonStatus.PUBLISHED, datetime.now(UTC)
        session.flush()
    result = RkiLessonImporter(session, doc, author.id).run()
    lesson = session.get(Lesson, result.lesson_id)
    if result.created or reopened:
        # A new lesson waits on the list until the administrator publishes it.
        lesson.status, lesson.published_at = LessonStatus.DRAFT, None
    session.flush()
    return lesson.id


def upload(session: Session, doc: object, author: UserAccount, *, apply: bool) -> UploadReport:
    errors = _shape(doc)
    if errors:
        return UploadReport(ok=False, action="invalid", errors=errors)
    report = _describe(doc)

    missing = sorted(key for key in _media_keys(doc) if media_path(key) is None)
    report.errors += [f"media file not on the server: {key}" for key in missing]

    found = _existing(session, doc)
    if found is not None:
        report.lesson_id = found.id
        report.current_revision, report.current_status = found.revision, found.status
        if found.status == LessonStatus.WITHDRAWN:
            report.action = "unchanged"
            report.errors.append("the lesson is withdrawn: publish it before loading a new revision")
        elif report.revision <= found.revision:
            report.action = "unchanged"
            report.errors.append(f"the lesson already has revision {found.revision}: "
                                 "raise lesson.revision to replace it")
        elif found.status == LessonStatus.REVIEW:
            report.action = "unchanged"
            report.errors.append("the lesson is in review")
        else:
            report.action = "revise"
    else:
        report.action = "create"
    if report.errors:
        return report

    # Dry run: the importer and the database say whether the file holds.
    trial = session.begin_nested()
    try:
        report.lesson_id = _import(session, doc, author, found)
    except (LessonFileError, KeyError, TypeError, ValueError, DBAPIError) as exc:
        report.errors.append(_reason(exc))
    finally:
        trial.rollback()
    if report.errors:
        return report
    if found is None:
        report.lesson_id = None
    report.ok = True
    if apply:
        report.lesson_id = _import(session, doc, author, _existing(session, doc))
    return report


def _reason(exc: Exception) -> str:
    if isinstance(exc, KeyError):
        return f"a required field is missing: {exc.args[0]!r}"
    if isinstance(exc, DBAPIError):
        diag = getattr(exc.orig, "diag", None)
        name = getattr(diag, "constraint_name", None)
        first = str(exc.orig).splitlines()[0] if exc.orig else str(exc)
        return f"the database refused the lesson ({name}): {first}" if name else f"the database refused the lesson: {first}"
    return str(exc)
