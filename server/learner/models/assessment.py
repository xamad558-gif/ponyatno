"""learner group 3/3 — assessment: quiz, quiz_question.

Tables 28–29 of 29. Owner: learner subsystem.

Questions are generated **procedurally from the database**: pick lexemes
matching level / topic / grammar point, take the correct answer from the
content tables, draw distractors from the same topic and part of speech. No
model is involved, and the teacher can always build a test.

``source`` and ``status`` exist from day one so that adding an AI generator
later changes no schema. They answer different questions::

    source : procedural | ai | teacher   — who produced the questions
    status : draft | approved            — where it stands

An AI quiz is ``source='ai', status='draft'`` until a teacher approves it,
and then ``source='ai', status='approved'`` — which still reads correctly.
Morphology is verified against ``verb_form`` either way: the generator may
invent context, never the correct answer.
"""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.base import Base, IdMixin, TimestampMixin
from ...core.constants import ExerciseKind, enum_check


class Quiz(Base, IdMixin, TimestampMixin):
    """A generated test.

    ``seed`` makes generation reproducible: the same parameters rebuild the
    same paper. That is useful for tests of the generator and it lets a
    teacher regenerate a lost quiz exactly.
    """

    __tablename__ = "quiz"

    author_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user_account.id", ondelete="RESTRICT"), nullable=False
    )
    study_group_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("study_group.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)

    # Generation parameters, kept so the paper can be explained and rebuilt.
    level_code: Mapped[str | None] = mapped_column(
        Text, ForeignKey("level.code", ondelete="SET NULL")
    )
    topic_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("topic.id", ondelete="SET NULL")
    )
    grammar_code: Mapped[str | None] = mapped_column(
        Text, ForeignKey("grammar_rule.code", ondelete="SET NULL")
    )
    learning_list_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("learning_list.id", ondelete="SET NULL")
    )
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    kinds: Mapped[list | None] = mapped_column(JSONB)
    seed: Mapped[int | None] = mapped_column(BigInteger)
    # 004: which state of the exercise bank the quiz was generated from
    # (Д-51). Same seed + same content_version = same set of questions. The
    # exact set that was handed out is the quiz_question rows themselves:
    # each names its source and keeps a snapshot, and published sources are
    # withdrawn, never deleted (Д-52), so the ids do not go NULL.
    content_version: Mapped[str] = mapped_column(
        Text, nullable=False,
        comment="версия банка упражнений на момент генерации (Д-51)",
    )

    source: Mapped[str] = mapped_column(Text, nullable=False, server_default="procedural")
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="draft")

    questions: Mapped[list["QuizQuestion"]] = relationship(
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.position",
    )

    __table_args__ = (
        # source answers "who made it", status answers "where is it".
        # Mixing them gave the nonsense state source='ai_draft',
        # status='approved'.
        enum_check("source", ("procedural", "ai", "teacher"), name="source_valid"),
        enum_check("status", ("draft", "approved"), name="status_valid"),
        CheckConstraint(
            "question_count BETWEEN 1 AND 50", name="question_count_range"
        ),
        CheckConstraint(
            "length(btrim(content_version)) > 0", name="content_version_not_blank"
        ),
        Index("ix_quiz_author_id_created_at", "author_id", "created_at"),
        Index("ix_quiz_study_group_id", "study_group_id"),
        Index("ix_quiz_level_code", "level_code"),
        Index("ix_quiz_topic_id", "topic_id"),
        Index("ix_quiz_grammar_code", "grammar_code"),
        Index("ix_quiz_learning_list_id", "learning_list_id"),
    )


class QuizQuestion(Base, IdMixin, TimestampMixin):
    """One question, frozen at generation time.

    The snapshots are the point. A quiz generated in November and answered in
    November must not change because the underlying sentence was edited in
    December. The content references stay for analysis; the snapshots are what
    the paper actually said.

    ``correct_snapshot`` never reaches the client: quiz answers are graded
    server-side, always. Lesson practice is the only place validation data is
    sent out, and even there the server re-verifies before anything is
    recorded.
    """

    __tablename__ = "quiz_question"

    quiz_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("quiz.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)

    exercise_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("exercise.id", ondelete="SET NULL")
    )
    lexeme_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("lexeme.id", ondelete="SET NULL")
    )
    verb_form_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("verb_form.id", ondelete="SET NULL")
    )
    grammar_code: Mapped[str | None] = mapped_column(Text)

    prompt_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    options_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    correct_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)

    quiz: Mapped[Quiz] = relationship(back_populates="questions")

    __table_args__ = (
        UniqueConstraint("quiz_id", "position"),
        CheckConstraint("position > 0", name="position_positive"),
        # 004: one list of kinds for both subsystems (Д-53) - the same
        # ExerciseKind as exercise.kind, so a new kind reaches both CHECKs.
        enum_check("kind", ExerciseKind, name="kind_valid"),
        Index("ix_quiz_question_exercise_id", "exercise_id"),
        Index("ix_quiz_question_lexeme_id", "lexeme_id"),
        Index("ix_quiz_question_verb_form_id", "verb_form_id"),
    )
