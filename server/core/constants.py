"""Closed value sets used across the schema.

We store these as ``text`` columns with a ``CHECK`` constraint rather than
native PostgreSQL ``ENUM`` types: adding a value to a native enum is easy,
but removing or reordering one requires rebuilding the type and every column
that uses it.

``Base`` must not know that a ``quiz`` or a ``verb`` exists, so these live
here and not in ``base.py``.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Iterable

from sqlalchemy import CheckConstraint

SUPPORTED_LANGS: tuple[str, ...] = ("ru", "ar", "en", "fr")
"""Mirrors the ``lang_code`` DOMAIN in db_types.py. Keep both in sync."""


# --- content -----------------------------------------------------------------

class PublishStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"


class LessonStatus(StrEnum):
    DRAFT = "draft"
    REVIEW = "review"
    PUBLISHED = "published"
    WITHDRAWN = "withdrawn"      # 004: published content is withdrawn (Д-52)


class ContentStatus(StrEnum):
    """exercise and grammar_rule: draft -> published -> withdrawn (Д-52)."""

    DRAFT = "draft"
    PUBLISHED = "published"
    WITHDRAWN = "withdrawn"


class LexemeStatus(StrEnum):
    """004: a word has no draft stage of its own; it is active or withdrawn."""

    ACTIVE = "active"
    WITHDRAWN = "withdrawn"


class CardStatus(StrEnum):
    """004: a card of withdrawn content is suspended, not deleted (Д-61а)."""

    ACTIVE = "active"
    SUSPENDED = "suspended"


class LessonItemType(StrEnum):
    VOCABULARY = "vocabulary"
    VERB = "verb"
    SENTENCE = "sentence"
    GRAMMAR = "grammar"
    DIALOGUE = "dialogue"
    EXERCISE = "exercise"
    SCENE = "scene"          # 003: an interactive picture with numbered words


class ImageSource(StrEnum):
    """Where a picture came from - decides what the license line must say."""

    PHOTO = "photo"
    ILLUSTRATION = "illustration"
    AI_GENERATED = "ai_generated"


class ImageMime(StrEnum):
    JPEG = "image/jpeg"
    PNG = "image/png"
    WEBP = "image/webp"
    SVG = "image/svg+xml"


class PartOfSpeech(StrEnum):
    NOUN = "noun"
    VERB = "verb"
    ADJ = "adj"
    ADV = "adv"
    PREP = "prep"
    PRONOUN = "pronoun"
    NUMERAL = "numeral"
    PHRASE = "phrase"


class Gender(StrEnum):
    M = "m"
    F = "f"
    N = "n"


class Tense(StrEnum):
    PRESENT = "present"
    PAST = "past"
    FUTURE = "future"


class Number(StrEnum):
    SG = "sg"
    PL = "pl"


class Aspect(StrEnum):
    IMPERFECTIVE = "нсв"
    PERFECTIVE = "св"


class ExerciseKind(StrEnum):
    MCQ = "mcq"
    FILL_BLANK = "fill_blank"
    MATCH = "match"
    ORDER = "order"
    LISTEN = "listen"
    CONJUGATION = "conjugation"
    LOCATE = "locate"        # 003: "where is it in the picture?"


class AnswerMode(StrEnum):
    CLIENT = "client"
    SERVER = "server"


class ContentSource(StrEnum):
    AUTHORED = "authored"
    GENERATED = "generated"


class ReviewDecision(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"


# --- users -------------------------------------------------------------------

class UserRole(StrEnum):
    STUDENT = "student"
    TEACHER = "teacher"
    EDITOR = "editor"
    ADMIN = "admin"


# --- learner (owned by the learner subsystem, declared here for one source) ---

class AttemptKind(StrEnum):
    QUIZ = "quiz"
    PRACTICE = "practice"
    REVIEW = "review"


class AttemptStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    ABANDONED = "abandoned"


class CardType(StrEnum):
    MEANING = "meaning"
    VERB_CONJUGATION = "verb_conjugation"
    GRAMMAR = "grammar"


class ProgressStatus(StrEnum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


# --- helpers -----------------------------------------------------------------

def lang_map_checks(column: str, *, requires_ru: bool = False) -> list[CheckConstraint]:
    """Constraints for a jsonb column holding ``{"ru": "...", "ar": "..."}``.

    ``is_lang_map`` (created in 002) rejects a non-object and any key outside
    the supported languages, so ``"AR"`` or ``"arabic"`` fails at INSERT
    instead of surfacing as a translation that is silently "missing".
    Titles additionally must carry the Russian text: it is the target
    language and the one string every screen can always show.
    """
    out = [CheckConstraint(f"is_lang_map({column})", name=f"{column}_lang_map")]
    if requires_ru:
        out.append(
            CheckConstraint(f"{column} ->> 'ru' IS NOT NULL", name=f"{column}_has_ru")
        )
    return out


def stress_checks(plain: str, stressed: str) -> list[CheckConstraint]:
    """The stress mark is a combining acute (U+0301). The plain column must
    never contain it, and the stressed column must equal the plain one plus
    the mark - otherwise search and display silently disagree."""
    return [
        CheckConstraint(f'strpos("{plain}", chr(769)) = 0', name=f"{plain}_without_stress"),
        CheckConstraint(
            f'"{stressed}" IS NULL OR replace("{stressed}", chr(769), \'\') = "{plain}"',
            name=f"{stressed}_matches",
        ),
    ]


def percent_check(column: str) -> CheckConstraint:
    """A point on a picture, in percent of its width or height.

    Percent, not pixels: the same coordinates stay right when the picture is
    shown at another size or re-exported at another resolution."""
    return CheckConstraint(
        f"{column} IS NULL OR ({column} >= 0 AND {column} <= 100)",
        name=f"{column}_percent",
    )


def enum_check(column: str, values: Iterable[str], name: str) -> CheckConstraint:
    """Build a named ``col IN (...)`` constraint.

    The name is required: the ``ck`` naming convention uses
    ``%(constraint_name)s``, so an unnamed CHECK cannot be generated — and an
    unnamed constraint cannot be dropped cleanly in ``downgrade``.
    """
    rendered = ", ".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{column} IN ({rendered})", name=name)
