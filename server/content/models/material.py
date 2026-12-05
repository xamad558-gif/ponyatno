"""content group 3/5 — learning material: grammar_rule, dialogue,
dialogue_line, exercise.

Tables 12–15 of 31. Owner: content subsystem.

``exercise`` is the boundary object of the whole project: it is authored on
the content side, rendered by the client, copied into ``quiz_question`` when
a teacher generates a test, and referenced by ``attempt_answer`` when a
student answers. Everything downstream — error analysis, review scheduling,
teacher reports — keys off the ``grammar_code`` it carries.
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
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.base import Base, IdMixin, TimestampMixin
from ...core.constants import (
    AnswerMode,
    ContentSource,
    ContentStatus,
    ExerciseKind,
    PublishStatus,
    enum_check,
    lang_map_checks,
    percent_check,
)


class GrammarRule(Base, IdMixin, TimestampMixin):
    """A grammar point, and the analytical tag used across the system.

    ``code`` is the single canonical identifier: exercises carry it, answers
    copy it, weakness analysis groups by it, and the review scheduler targets
    it. A separate grammar_tag table was considered and rejected — the rule
    *is* the tag, and two tables for one entity only invite drift.

    The unique constraint is what makes 'case-prep-place' and
    'case_prep_place' impossible to both exist.
    """

    __tablename__ = "grammar_rule"

    code: Mapped[str] = mapped_column(Text, nullable=False)
    level_code: Mapped[str] = mapped_column(
        Text, ForeignKey("level.code", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # Per-language explanation text. Rendered as markdown_basic: bold, italic,
    # inline code, paragraphs, lists. No headings, tables, links or raw HTML —
    # the contract defines the set, and the client sanitises to it.
    explanation: Mapped[dict | None] = mapped_column(JSONB)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default=ContentStatus.DRAFT
    )
    # 004: published content is withdrawn, never deleted (Д-52).
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("code"),
        CheckConstraint("code ~ '^[a-z][a-z0-9_]*$'", name="code_format"),
        # position orders the rules inside a level, so two rules cannot claim
        # the same slot — same pattern as topic and lesson.
        UniqueConstraint("level_code", "position"),
        CheckConstraint("position > 0", name="position_positive"),
        enum_check("status", ContentStatus, name="status_valid"),
        CheckConstraint(
            "(status = 'withdrawn') = (withdrawn_at IS NOT NULL)",
            name="withdrawn_at_matches_status",
        ),
        # No index on level_code alone: UNIQUE(level_code, position) covers it.
        *lang_map_checks("title", requires_ru=True),
        *lang_map_checks("explanation"),
    )


class Dialogue(Base, IdMixin, TimestampMixin):
    """A listening item: recorded audio, or an embedded YouTube video."""

    __tablename__ = "dialogue"

    topic_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("topic.id", ondelete="RESTRICT"), nullable=False
    )
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[dict] = mapped_column(JSONB, nullable=False)
    audio_key: Mapped[str | None] = mapped_column(Text)
    # Embedded through the official player — nothing is downloaded or
    # re-hosted; the teaching layer is built around the video.
    youtube_id: Mapped[str | None] = mapped_column(Text)
    level_code: Mapped[str] = mapped_column(
        Text, ForeignKey("level.code", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default=PublishStatus.DRAFT
    )

    lines: Mapped[list["DialogueLine"]] = relationship(
        back_populates="dialogue",
        cascade="all, delete-orphan",
        order_by="DialogueLine.position",
    )

    __table_args__ = (
        UniqueConstraint("slug"),
        enum_check("status", PublishStatus, name="status_valid"),
        *lang_map_checks("title", requires_ru=True),
        Index("ix_dialogue_topic_id", "topic_id"),
        Index("ix_dialogue_level_code", "level_code"),
    )


class DialogueLine(Base, IdMixin, TimestampMixin):
    """One line of a dialogue, pointing at a real sentence row.

    Note the correction made during review: the line references
    ``sentence_id``, NOT the sentence's ``group_id``. ``group_id`` is not
    unique in ``sentence`` — that is its whole purpose — so it cannot be a
    foreign key, and a group reference would be unenforceable. Translations
    are still reachable: read the line's sentence, then every sentence
    sharing its group_id.

    Storing lines as rows rather than one text blob is what makes per-line
    playback, shadowing, current-line highlighting and per-line comprehension
    questions possible later.
    """

    __tablename__ = "dialogue_line"

    dialogue_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("dialogue.id", ondelete="CASCADE"), nullable=False
    )
    sentence_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("sentence.id", ondelete="RESTRICT"), nullable=False
    )
    speaker: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    # 003: the scene behind this line, and where the speaker's face is on it
    # (the client draws the speaking circle there). Percent, like image_spot.
    image_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("media_asset.id", ondelete="RESTRICT")
    )
    speaker_x: Mapped[float | None] = mapped_column(Numeric(5, 2))
    speaker_y: Mapped[float | None] = mapped_column(Numeric(5, 2))

    dialogue: Mapped[Dialogue] = relationship(back_populates="lines")

    __table_args__ = (
        UniqueConstraint("dialogue_id", "position"),
        CheckConstraint("position > 0", name="position_positive"),
        CheckConstraint(
            "(speaker_x IS NULL) = (speaker_y IS NULL)", name="speaker_point_pair"
        ),
        CheckConstraint(
            "speaker_x IS NULL OR image_id IS NOT NULL",
            name="speaker_point_needs_image",
        ),
        percent_check("speaker_x"),
        percent_check("speaker_y"),
        Index("ix_dialogue_line_sentence_id", "sentence_id"),
        Index("ix_dialogue_line_image_id", "image_id"),
    )


class Exercise(Base, IdMixin, TimestampMixin):
    """An authored exercise.

    Two distinctions matter more than anything else in this table.

    **answer_mode** separates practice from assessment:

        client — practice inside a lesson. ``correct`` IS sent to the client,
                 so feedback is instant and works offline. The result is still
                 re-verified server-side before it touches mastery or a
                 teacher report: the client displays the verdict, the server
                 decides it.
        server — anything whose score counts. ``correct`` never leaves the
                 backend; quiz questions are served from /me/quizzes/{id},
                 not from the lesson endpoint.

    **grammar_code** is what makes error analysis possible. Without it an
    answer records "wrong on question 12"; with it, "wrong on
    case_prep_place" — which is a fact the system can act on.

    Generated quiz questions are NOT stored here; they live in
    ``quiz_question`` with their own frozen snapshot. This table holds
    material a human (or a reviewed generator) wrote.
    """

    __tablename__ = "exercise"

    kind: Mapped[str] = mapped_column(Text, nullable=False)
    answer_mode: Mapped[str] = mapped_column(
        Text, nullable=False, default=AnswerMode.CLIENT
    )

    level_code: Mapped[str] = mapped_column(
        Text, ForeignKey("level.code", ondelete="RESTRICT"), nullable=False
    )
    topic_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("topic.id", ondelete="SET NULL")
    )
    lesson_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("lesson.id", ondelete="SET NULL")
    )
    grammar_code: Mapped[str | None] = mapped_column(
        Text, ForeignKey("grammar_rule.code", ondelete="RESTRICT")
    )

    # What the exercise is about, when it is about one thing. Lets the
    # procedural generator pick distractors from the same topic and part of
    # speech, and lets the scheduler credit the right review card.
    #
    # At most one of the two is set — they are two levels of precision, not
    # two facts:
    #     lexeme_id     → the word or verb in general
    #     verb_form_id  → one specific inflected form
    #     both NULL     → a grammar or comprehension exercise
    # verb_form already carries verb_lexeme_id, so filling both would allow
    # говорить paired with a form of читать.
    lexeme_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("lexeme.id", ondelete="CASCADE")
    )
    verb_form_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("verb_form.id", ondelete="CASCADE")
    )

    # 003: the picture the exercise is asked about. Required for 'locate',
    # whose payload lists the points to choose from and whose `correct` is
    # one image_spot.position (Д-47). A foreign key, not an id inside
    # payload, so the picture cannot be deleted under a published exercise.
    image_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("media_asset.id", ondelete="RESTRICT")
    )

    prompt_target: Mapped[str | None] = mapped_column(Text)
    prompt_explain: Mapped[dict | None] = mapped_column(JSONB)
    hint_explain: Mapped[dict | None] = mapped_column(JSONB)
    # Options, blanks, pairs — shape depends on `kind`, validated by the
    # Pydantic model for that kind, not by the database.
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    correct: Mapped[dict] = mapped_column(JSONB, nullable=False)

    source: Mapped[str] = mapped_column(
        Text, nullable=False, default=ContentSource.AUTHORED
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default=ContentStatus.DRAFT
    )
    # 004: published content is withdrawn, never deleted (Д-52).
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        enum_check("kind", ExerciseKind, name="kind_valid"),
        enum_check("answer_mode", AnswerMode, name="answer_mode_valid"),
        enum_check("source", ContentSource, name="source_valid"),
        enum_check("status", ContentStatus, name="status_valid"),
        CheckConstraint(
            "(status = 'withdrawn') = (withdrawn_at IS NOT NULL)",
            name="withdrawn_at_matches_status",
        ),
        CheckConstraint(
            "num_nonnulls(lexeme_id, verb_form_id) <= 1",
            name="at_most_one_target",
        ),
        # V1 POLICY, not a technical necessity. A conjugation drill could in
        # principle be analysed through verb_form_id alone. We require the
        # grammar link because aggregated error analysis by grammar point is
        # a declared feature of the system:
        #
        #   В рамках V1 каждое упражнение типа conjugation обязательно
        #   связывается с грамматическим правилом для последующего
        #   агрегированного анализа ошибок.
        #
        # If a "drill this one verb" exercise type is ever wanted, this is
        # the constraint to revisit — deliberately, not by accident.
        CheckConstraint(
            "kind <> 'conjugation' OR grammar_code IS NOT NULL",
            name="conjugation_needs_grammar_code",
        ),
        CheckConstraint(
            "kind <> 'locate' OR image_id IS NOT NULL", name="locate_needs_image"
        ),
        *lang_map_checks("prompt_explain"),
        *lang_map_checks("hint_explain"),
        Index("ix_exercise_grammar_code", "grammar_code"),
        Index("ix_exercise_lesson_id", "lesson_id"),
        Index("ix_exercise_topic_id", "topic_id"),
        Index("ix_exercise_lexeme_id", "lexeme_id"),
        Index("ix_exercise_verb_form_id", "verb_form_id"),
        Index("ix_exercise_image_id", "image_id"),
        # The generator's hot path: "give me published exercises for this
        # level and grammar point".
        Index("ix_exercise_level_code_grammar_code_status", "level_code",
              "grammar_code", "status"),
    )
