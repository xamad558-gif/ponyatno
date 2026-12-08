"""content group 1/5 — curriculum: level, topic, lesson, lesson_item.

Tables 2–5 of 31. Owner: content subsystem.

Deletion policy in this group:
  * child rows (``lesson_item``)            → CASCADE
  * curriculum parents (``level``, ``topic``) → RESTRICT, so a level with
    lessons cannot vanish by accident
  * referenced content (lexeme, dialogue …) → RESTRICT, so a word used by a
    published lesson cannot be deleted out from under it
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.base import Base, IdMixin, TimestampMixin
from ...core.constants import (
    LessonItemType,
    LessonStatus,
    PublishStatus,
    enum_check,
    lang_map_checks,
)


class Level(Base, TimestampMixin):
    """CEFR-style level. Natural text key ('pre_a1', 'a1') — stable, readable
    in every foreign key, and there will never be more than a handful."""

    __tablename__ = "level"

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[dict] = mapped_column(JSONB, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    # 003: the campus map; its topics are points in image_spot (Д-45).
    map_image_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("media_asset.id", ondelete="RESTRICT")
    )

    topics: Mapped[list["Topic"]] = relationship(back_populates="level")

    __table_args__ = (
        UniqueConstraint("position"),
        CheckConstraint("code ~ '^[a-z][a-z0-9_]*$'", name="code_format"),
        CheckConstraint("position > 0", name="position_positive"),
        *lang_map_checks("title", requires_ru=True),
        Index("ix_level_map_image_id", "map_image_id"),
    )


class Topic(Base, IdMixin, TimestampMixin):
    """A real-life situation: Дом, Университет, Магазин."""

    __tablename__ = "topic"

    level_code: Mapped[str] = mapped_column(
        Text, ForeignKey("level.code", ondelete="RESTRICT"), nullable=False
    )
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[dict] = mapped_column(JSONB, nullable=False)
    description: Mapped[dict | None] = mapped_column(JSONB)
    icon: Mapped[str | None] = mapped_column(Text)
    # 003: the plan of the place (university -> dean's office, lecture hall,
    # buffet); its lessons are points in image_spot (Д-45).
    plan_image_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("media_asset.id", ondelete="RESTRICT")
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default=PublishStatus.DRAFT
    )

    level: Mapped[Level] = relationship(back_populates="topics")
    lessons: Mapped[list["Lesson"]] = relationship(back_populates="topic")

    __table_args__ = (
        UniqueConstraint("level_code", "slug"),
        UniqueConstraint("level_code", "position"),
        enum_check("status", PublishStatus, name="status_valid"),
        CheckConstraint("position > 0", name="position_positive"),
        # No index on level_code alone: both UNIQUEs above start with it.
        *lang_map_checks("title", requires_ru=True),
        *lang_map_checks("description"),
        Index("ix_topic_plan_image_id", "plan_image_id"),
    )


class Lesson(Base, IdMixin, TimestampMixin):
    """One lesson inside a topic.

    ``revision`` is allocated when a new editable candidate is opened — not
    at publish time. The cycle is::

        published revision 3
          → editor opens a candidate  → revision 4, status=draft
          → sent for review           → status=review   (still revision 4)
          → approved / rejected       → content_review.revision = 4
          → published                 → status=published, revision stays 4

    Incrementing only at publish would leave an edited draft carrying the
    previously published number, so a reviewer's approval of "revision 3"
    could refer to content that differs from published revision 3.
    A lesson file with a higher ``lesson.revision`` is the other way a
    revision is created: the importer rebuilds the published lesson from it
    (Д-60). ``attempt.lesson_revision`` and ``lesson_progress.lesson_revision``
    (migration 004, Д-61) record the number, so it stays knowable which
    version a student actually studied.
    """

    __tablename__ = "lesson"

    topic_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("topic.id", ondelete="RESTRICT"), nullable=False
    )
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[dict] = mapped_column(JSONB, nullable=False)
    objective: Mapped[dict | None] = mapped_column(JSONB)
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    status: Mapped[str] = mapped_column(
        Text, nullable=False, default=LessonStatus.DRAFT
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    author_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user_account.id", ondelete="RESTRICT"), nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 004: published content is withdrawn, never deleted (Д-52).
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 003: the picture on the lesson's opening screen (Д-45).
    cover_image_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("media_asset.id", ondelete="RESTRICT")
    )

    topic: Mapped[Topic] = relationship(back_populates="lessons")
    items: Mapped[list["LessonItem"]] = relationship(
        back_populates="lesson",
        cascade="all, delete-orphan",
        order_by="LessonItem.position",
    )

    __table_args__ = (
        UniqueConstraint("topic_id", "slug"),
        UniqueConstraint("topic_id", "position"),
        enum_check("status", LessonStatus, name="status_valid"),
        CheckConstraint("revision >= 1", name="revision_positive"),
        CheckConstraint("position > 0", name="position_positive"),
        # A published lesson always has a timestamp; a draft never does.
        CheckConstraint(
            # 004: a withdrawn lesson keeps the date it was published, and
            # only something that was published can be withdrawn (Д-52).
            "(status IN ('published', 'withdrawn')) = (published_at IS NOT NULL)",
            name="published_at_matches_status",
        ),
        CheckConstraint(
            "(status = 'withdrawn') = (withdrawn_at IS NOT NULL)",
            name="withdrawn_at_matches_status",
        ),
        *lang_map_checks("title", requires_ru=True),
        *lang_map_checks("objective"),
        Index("ix_lesson_topic_id_status", "topic_id", "status"),
        Index("ix_lesson_author_id", "author_id"),
        Index("ix_lesson_cover_image_id", "cover_image_id"),
    )


class LessonItem(Base, IdMixin, TimestampMixin):
    """One ordered step of a lesson, pointing at exactly one content row.

    Five nullable foreign keys with a CHECK, rather than a single polymorphic
    ``ref_id``: this way the database enforces referential integrity, which a
    polymorphic reference cannot.

    ``vocabulary`` and ``verb`` share ``lexeme_id`` on purpose — a verb is a
    lexeme with ``pos = 'verb'``. The two item types are *teaching modes*,
    not parts of speech: a verb may legitimately appear as plain vocabulary
    (meaning only) before the lesson that teaches its conjugation.

    ``options`` narrows what this lesson shows of a larger entity::

        {"tenses": ["present"], "persons": [1, 2], "numbers": ["sg"]}

    NULL means everything available. Without it the service would have to
    guess the scope from the level — which is exactly the guessing the API
    contract forbids.
    """

    __tablename__ = "lesson_item"

    lesson_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("lesson.id", ondelete="CASCADE"), nullable=False
    )
    item_type: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    options: Mapped[dict | None] = mapped_column(JSONB)

    lexeme_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("lexeme.id", ondelete="RESTRICT")
    )
    sentence_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("sentence.id", ondelete="RESTRICT")
    )
    grammar_rule_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("grammar_rule.id", ondelete="RESTRICT")
    )
    dialogue_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("dialogue.id", ondelete="RESTRICT")
    )
    exercise_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("exercise.id", ondelete="RESTRICT")
    )
    # 003: item_type='scene' - an interactive picture whose numbered points
    # are the words of the lesson (Д-46).
    media_asset_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("media_asset.id", ondelete="RESTRICT")
    )

    lesson: Mapped[Lesson] = relationship(back_populates="items")

    __table_args__ = (
        UniqueConstraint("lesson_id", "position"),
        enum_check("item_type", LessonItemType, name="item_type_valid"),
        CheckConstraint("position > 0", name="position_positive"),
        # Exactly one reference — blocks zero refs and two refs.
        CheckConstraint(
            "num_nonnulls(lexeme_id, sentence_id, grammar_rule_id, "
            "dialogue_id, exercise_id, media_asset_id) = 1",
            name="exactly_one_ref",
        ),
        # ...and it must be the *right* reference for the declared type.
        # num_nonnulls alone would happily accept item_type='grammar' with
        # dialogue_id filled in.
        CheckConstraint(
            "(item_type IN ('vocabulary', 'verb') AND lexeme_id IS NOT NULL) "
            "OR (item_type = 'sentence' AND sentence_id IS NOT NULL) "
            "OR (item_type = 'grammar'  AND grammar_rule_id IS NOT NULL) "
            "OR (item_type = 'dialogue' AND dialogue_id IS NOT NULL) "
            "OR (item_type = 'exercise' AND exercise_id IS NOT NULL) "
            "OR (item_type = 'scene'    AND media_asset_id IS NOT NULL)",
            name="type_matches_ref",
        ),
        # Every FK used in a JOIN or checked by RESTRICT on delete needs its
        # own index; PostgreSQL creates none automatically. lesson_id is
        # already covered by uq_lesson_item_lesson_id_position.
        Index("ix_lesson_item_lexeme_id", "lexeme_id"),
        Index("ix_lesson_item_sentence_id", "sentence_id"),
        Index("ix_lesson_item_grammar_rule_id", "grammar_rule_id"),
        Index("ix_lesson_item_dialogue_id", "dialogue_id"),
        Index("ix_lesson_item_exercise_id", "exercise_id"),
        Index("ix_lesson_item_media_asset_id", "media_asset_id"),
    )
