"""learner group 2/3 — personal learning: attempt, attempt_answer,
lesson_progress, review_card.

Tables 24–27 of 29. Owner: learner subsystem.

This is the heart of the personalised-learning half of the platform. The
student learns alone; the teacher's view is built from the same rows, never
from a parallel set of them — ``attempt_answer`` grouped by one user is a
personal weakness report, grouped by a group's members it is the teacher's
report. One query, two features.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.base import Base, IdMixin, TimestampMixin
from ...core.constants import (
    AttemptKind,
    AttemptStatus,
    CardStatus,
    CardType,
    ProgressStatus,
    enum_check,
)


class Attempt(Base, IdMixin, TimestampMixin):
    """A session: one sitting of a quiz, a practice run, or a review queue.

    ``kind`` is what separates the three:

        quiz     — a real test. quiz_id required, score counts.
        practice — free drilling inside a lesson. Repeats are legitimate.
        review   — the day's spaced-repetition queue.

    ``lesson_revision`` records which version of the lesson was answered, so
    a later edit does not rewrite history.

    There is deliberately **no** CHECK requiring quiz_id when kind='quiz'. It
    would contradict ``ON DELETE SET NULL``: deleting a quiz that has history
    would try to null the column and be refused by the check, so the delete
    could never succeed. A historical row with kind='quiz' and quiz_id NULL is
    legitimate — ``attempt_answer.question_snapshot`` still holds what the
    student saw. The rule "a NEW quiz attempt needs a quiz_id" belongs to the
    service layer, where it applies only at creation time.
    """

    __tablename__ = "attempt"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user_account.id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=AttemptStatus.IN_PROGRESS
    )

    quiz_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("quiz.id", ondelete="SET NULL")
    )
    lesson_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("lesson.id", ondelete="SET NULL")
    )
    lesson_revision: Mapped[int | None] = mapped_column(Integer)

    score: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    answers: Mapped[list["AttemptAnswer"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )

    __table_args__ = (
        enum_check("kind", AttemptKind, name="kind_valid"),
        enum_check("status", AttemptStatus, name="status_valid"),
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name="completed_after_start",
        ),
        CheckConstraint("score IS NULL OR score BETWEEN 0 AND 100", name="score_range"),
        Index("ix_attempt_user_id_started_at", "user_id", "started_at"),
        Index("ix_attempt_quiz_id", "quiz_id"),
        Index("ix_attempt_lesson_id", "lesson_id"),
    )


class AttemptAnswer(Base, IdMixin, TimestampMixin):
    """One answer event.

    Four identifiers, four different questions — do not conflate them:

        exercise_id      what is being practised
        quiz_question_id which question of a quiz (NULL in free practice)
        item_instance_id which *presentation* of it — the server issues one
                         each time it serves a practice item, because
                         answering говорить three times in a session is three
                         real attempts, not a duplicate
        client_token     which HTTP request — idempotency across retries

    ``grammar_code`` is copied, not joined: weakness analysis becomes a single
    table aggregation (the most frequent query in the system), and the record
    stays correct if the exercise is later edited or deleted.

    ``is_correct`` is computed on the server from ``exercise.correct``. A
    verdict arriving from a browser is a display artefact, never written here
    as fact.
    """

    __tablename__ = "attempt_answer"

    attempt_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("attempt.id", ondelete="CASCADE"), nullable=False
    )
    client_token: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    item_instance_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))

    quiz_question_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("quiz_question.id", ondelete="SET NULL")
    )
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
    # Reserved for finer error classification (wrong_ending, wrong_preposition
    # …). Empty in V1; the value set will be a closed enum in the application
    # the day it is used, never free text.
    error_code: Mapped[str | None] = mapped_column(Text)

    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    answer: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # Exactly what this student saw, frozen. quiz_question keeps its own
    # snapshot, but a teacher may edit a quiz after some students answered.
    question_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    attempt: Mapped[Attempt] = relationship(back_populates="answers")

    __table_args__ = (
        # Network identity: a retried request never doubles an answer.
        UniqueConstraint("attempt_id", "client_token"),
        CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0", name="duration_non_negative"
        ),
        # No index on attempt_id alone: UNIQUE(attempt_id, client_token) covers it.
        Index("ix_attempt_answer_quiz_question_id", "quiz_question_id"),
        Index("ix_attempt_answer_exercise_id", "exercise_id"),
        Index("ix_attempt_answer_lexeme_id", "lexeme_id"),
        Index("ix_attempt_answer_verb_form_id", "verb_form_id"),
        # Logical identity inside a quiz: one answer per question. Partial,
        # because quiz_question_id is NULL in free practice — and there,
        # repeating the same exercise is correct behaviour, so NO unique
        # constraint on exercise_id.
        Index(
            "uq_attempt_answer_attempt_id_quiz_question_id",
            "attempt_id",
            "quiz_question_id",
            unique=True,
            postgresql_where=text("quiz_question_id IS NOT NULL"),
        ),
        # The hot path: weakness analysis reads errors only.
        Index(
            "ix_attempt_answer_grammar_code_answered_at",
            "grammar_code",
            "answered_at",
            postgresql_where=text("NOT is_correct"),
        ),
    )


class LessonProgress(Base, TimestampMixin):
    """Per-lesson state, and nothing else.

    Topic and level percentages are NOT stored: they are
    ``completed lessons / total lessons`` and would otherwise drift out of
    sync with the lessons themselves. Derived data belongs in a query.
    """

    __tablename__ = "lesson_progress"

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user_account.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    lesson_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("lesson.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=ProgressStatus.NOT_STARTED
    )
    last_item_position: Mapped[int | None] = mapped_column(Integer)
    score: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 004: the revision of the lesson this result was earned on (Д-61). The
    # service writes lesson.revision when the student starts the lesson and
    # compares it on display ("the lesson changed after you finished it").
    lesson_revision: Mapped[int] = mapped_column(
        Integer, nullable=False,
        comment="редакция урока, на которой получен результат (Д-61)",
    )

    __table_args__ = (
        enum_check("status", ProgressStatus, name="status_valid"),
        CheckConstraint("lesson_revision >= 1", name="lesson_revision_positive"),
        CheckConstraint(
            "(status = 'completed') = (completed_at IS NOT NULL)",
            name="completed_at_matches_status",
        ),
        CheckConstraint("score IS NULL OR score BETWEEN 0 AND 100", name="score_range"),
        Index("ix_lesson_progress_user_id_status", "user_id", "status"),
        Index("ix_lesson_progress_lesson_id", "lesson_id"),
    )


class ReviewCard(Base, IdMixin, TimestampMixin):
    """One SM-2 scheduling record.

    ``card_type`` is what makes verb mastery honest: a student may know what
    ``говорить`` means (meaning: strong) and still fail ``говоришь``
    (verb_conjugation: weak). One card per aspect of knowing, not one per
    word.

    Exactly one reference, and it must match the card type — the same pattern
    as ``lesson_item``. Uniqueness is enforced by three partial indexes
    rather than one constraint, because a plain UNIQUE over nullable columns
    would let duplicates through: NULL ≠ NULL inside a unique index.

    ``due_at`` is timestamptz, not date: students may study from other time
    zones, and "today" has to mean today where they are.
    """

    __tablename__ = "review_card"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user_account.id", ondelete="RESTRICT"), nullable=False
    )
    card_type: Mapped[str] = mapped_column(Text, nullable=False)

    lexeme_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("lexeme.id", ondelete="CASCADE")
    )
    verb_form_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("verb_form.id", ondelete="CASCADE")
    )
    grammar_rule_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("grammar_rule.id", ondelete="CASCADE")
    )

    # SM-2 state.
    ease: Mapped[float] = mapped_column(
        Numeric(3, 2), nullable=False, server_default="2.50"
    )
    interval_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    repetitions: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    lapses: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 004: when the word, form or rule behind the card is withdrawn, the card
    # is suspended, not deleted - its history stays (Д-61а, Д-52). The daily
    # queue reads status = 'active'; ix_review_card_user_id_due_at serves it.
    status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=CardStatus.ACTIVE.value,
        comment="active | suspended - приостановлена при отзыве (Д-61а)",
    )
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        enum_check("status", CardStatus, name="status_known"),
        CheckConstraint(
            "(status = 'suspended') = (suspended_at IS NOT NULL)",
            name="suspended_at_matches_status",
        ),
        CheckConstraint(
            "num_nonnulls(lexeme_id, verb_form_id, grammar_rule_id) = 1",
            name="exactly_one_ref",
        ),
        CheckConstraint(
            "(card_type = 'meaning' AND lexeme_id IS NOT NULL) "
            "OR (card_type = 'verb_conjugation' AND verb_form_id IS NOT NULL) "
            "OR (card_type = 'grammar' AND grammar_rule_id IS NOT NULL)",
            name="type_matches_ref",
        ),
        enum_check("card_type", CardType, name="card_type_valid"),
        CheckConstraint("ease BETWEEN 1.30 AND 3.00", name="ease_range"),
        CheckConstraint("interval_days >= 0", name="interval_non_negative"),
        CheckConstraint("repetitions >= 0", name="repetitions_non_negative"),
        CheckConstraint("lapses >= 0", name="lapses_non_negative"),
        # The daily queue.
        Index("ix_review_card_user_id_due_at", "user_id", "due_at"),
        # The three target FKs need their own indexes: the partial unique
        # indexes below lead with user_id, so they do not serve a delete
        # cascading from lexeme, verb_form or grammar_rule.
        Index("ix_review_card_lexeme_id", "lexeme_id"),
        Index("ix_review_card_verb_form_id", "verb_form_id"),
        Index("ix_review_card_grammar_rule_id", "grammar_rule_id"),
        # One card per (user, target, type) — three partial unique indexes,
        # because NULL ≠ NULL would defeat a single combined constraint.
        Index(
            "uq_review_card_user_id_lexeme_id_card_type",
            "user_id", "lexeme_id", "card_type",
            unique=True,
            postgresql_where=text("lexeme_id IS NOT NULL"),
        ),
        Index(
            "uq_review_card_user_id_verb_form_id_card_type",
            "user_id", "verb_form_id", "card_type",
            unique=True,
            postgresql_where=text("verb_form_id IS NOT NULL"),
        ),
        Index(
            "uq_review_card_user_id_grammar_rule_id_card_type",
            "user_id", "grammar_rule_id", "card_type",
            unique=True,
            postgresql_where=text("grammar_rule_id IS NOT NULL"),
        ),
    )
