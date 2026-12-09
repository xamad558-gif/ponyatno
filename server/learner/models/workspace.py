"""learner group 1/3 — teacher workspace: study_group, group_invite,
group_member, learning_list, list_item, assignment, assignment_user.

Tables 17–23 of 29. Owner: learner subsystem.

Boundary rule, enforced by review not by the database: every table here may
reference content (``lesson_id``, ``lexeme_id``, ``quiz_id``) **read-only**.
Nothing in ``server/content`` references anything in this module.

Scope discipline: three assignment states, no resubmission, no messaging, no
attachments, no rubric. That is the line between "a teacher can set work"
and "we rebuilt Moodle".
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...core.base import Base, IdMixin, TimestampMixin
from ...core.constants import enum_check


class StudyGroup(Base, IdMixin, TimestampMixin):
    """A teacher's class.

    Named ``study_group`` because GROUP is a reserved word — quoting it
    forever in raw SQL buys nothing.
    """

    __tablename__ = "study_group"

    teacher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user_account.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )

    members: Mapped[list["GroupMember"]] = relationship(
        back_populates="group", cascade="all, delete-orphan"
    )

    __table_args__ = (
        # Also serves "groups of this teacher": teacher_id is its first column.
        UniqueConstraint("teacher_id", "name"),
    )


class GroupInvite(Base, IdMixin, TimestampMixin):
    """A join link, separate from the group so it can expire, be capped and
    be revoked without touching the group itself.

    Consumption must be atomic. Read-then-write (``SELECT uses_count`` then
    ``UPDATE``) lets twenty students opening the link in the same minute
    exceed max_uses::

        UPDATE group_invite
           SET uses_count = uses_count + 1
         WHERE token_hash = :t AND is_active
           AND uses_count < max_uses
           AND (expires_at IS NULL OR expires_at > now())
        RETURNING study_group_id;

    Zero rows means expired, revoked or full. One statement, no lock.
    """

    __tablename__ = "group_invite"

    study_group_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("study_group.id", ondelete="CASCADE"), nullable=False
    )
    created_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user_account.id", ondelete="RESTRICT"), nullable=False
    )
    # Hashed, never stored in the clear: a leaked backup must not hand out
    # working invitations.
    token_hash: Mapped[str] = mapped_column(Text, nullable=False)
    max_uses: Mapped[int] = mapped_column(Integer, nullable=False, server_default="50")
    uses_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )

    __table_args__ = (
        UniqueConstraint("token_hash"),
        CheckConstraint("max_uses > 0", name="max_uses_positive"),
        CheckConstraint("uses_count >= 0", name="uses_count_non_negative"),
        CheckConstraint("uses_count <= max_uses", name="uses_within_limit"),
        Index("ix_group_invite_study_group_id", "study_group_id"),
        Index("ix_group_invite_created_by", "created_by"),
    )


class GroupMember(Base, TimestampMixin):
    """Composite primary key: a student cannot be added to the same group
    twice, without needing a separate unique constraint."""

    __tablename__ = "group_member"

    study_group_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("study_group.id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user_account.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="active")
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    group: Mapped[StudyGroup] = relationship(back_populates="members")

    __table_args__ = (
        enum_check("status", ("active", "removed"), name="status_valid"),
        Index("ix_group_member_user_id", "user_id"),
    )


class LearningList(Base, IdMixin, TimestampMixin):
    """One table serving two features.

    Owned by a teacher and attached to a group → a teacher's word list.
    Owned by a student with no group          → "My Words".

    Same rows, same queries, same UI components. Two tables would have been
    two of everything for one difference of ownership.
    """

    __tablename__ = "learning_list"

    owner_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user_account.id", ondelete="RESTRICT"), nullable=False
    )
    study_group_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("study_group.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False, server_default="mixed")

    items: Mapped[list["ListItem"]] = relationship(
        back_populates="learning_list",
        cascade="all, delete-orphan",
        order_by="ListItem.position",
    )

    __table_args__ = (
        enum_check("kind", ("vocab", "verb", "mixed"), name="kind_valid"),
        Index("ix_learning_list_owner_user_id", "owner_user_id"),
        Index("ix_learning_list_study_group_id", "study_group_id"),
    )


class ListItem(Base, TimestampMixin):
    """A word in a list.

    Verbs need no separate column: a verb is a lexeme with ``pos='verb'``, so
    one list can hold nouns, verbs and adjectives together.

    ``lexeme_id`` is RESTRICT: a word sitting in a teacher's assigned list
    must not disappear from under it.
    """

    __tablename__ = "list_item"

    learning_list_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("learning_list.id", ondelete="CASCADE"),
        primary_key=True,
    )
    lexeme_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("lexeme.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")

    learning_list: Mapped[LearningList] = relationship(back_populates="items")

    __table_args__ = (
        # Two different rules: the primary key stops the same word appearing
        # twice; this stops two words claiming the same slot, which would make
        # the ordered relationship non-deterministic.
        # DEFERRABLE (Д-57, 005): checked at the end of the statement, so one
        # UPDATE can swap two words; a real duplicate is still rejected.
        UniqueConstraint("learning_list_id", "position",
                         deferrable=True, initially="IMMEDIATE"),
        CheckConstraint("position > 0", name="position_positive"),
        Index("ix_list_item_lexeme_id", "lexeme_id"),
    )


class Assignment(Base, IdMixin, TimestampMixin):
    """Work set for a group: a lesson, a word list, or a quiz.

    Same pattern as ``lesson_item``: separate nullable foreign keys plus two
    CHECKs, rather than a polymorphic ``ref_id`` the database cannot verify.
    """

    __tablename__ = "assignment"

    study_group_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("study_group.id", ondelete="CASCADE"), nullable=False
    )
    teacher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user_account.id", ondelete="RESTRICT"), nullable=False
    )
    assignment_type: Mapped[str] = mapped_column(Text, nullable=False)

    lesson_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("lesson.id", ondelete="RESTRICT")
    )
    learning_list_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("learning_list.id", ondelete="RESTRICT")
    )
    quiz_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("quiz.id", ondelete="RESTRICT")
    )

    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    recipients: Mapped[list["AssignmentUser"]] = relationship(
        back_populates="assignment", cascade="all, delete-orphan"
    )

    __table_args__ = (
        enum_check(
            "assignment_type", ("lesson", "list", "quiz"), name="type_valid"
        ),
        CheckConstraint(
            "num_nonnulls(lesson_id, learning_list_id, quiz_id) = 1",
            name="exactly_one_ref",
        ),
        CheckConstraint(
            "(assignment_type = 'lesson' AND lesson_id IS NOT NULL) "
            "OR (assignment_type = 'list' AND learning_list_id IS NOT NULL) "
            "OR (assignment_type = 'quiz' AND quiz_id IS NOT NULL)",
            name="type_matches_ref",
        ),
        CheckConstraint(
            "due_at IS NULL OR due_at > created_at", name="due_after_creation"
        ),
        Index("ix_assignment_study_group_id_created_at", "study_group_id", "created_at"),
        Index("ix_assignment_teacher_id", "teacher_id"),
        Index("ix_assignment_lesson_id", "lesson_id"),
        Index("ix_assignment_learning_list_id", "learning_list_id"),
        Index("ix_assignment_quiz_id", "quiz_id"),
    )


class AssignmentUser(Base, TimestampMixin):
    """One row per student per assignment. Three states, nothing more."""

    __tablename__ = "assignment_user"

    assignment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("assignment.id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user_account.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="assigned")
    score: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    assignment: Mapped[Assignment] = relationship(back_populates="recipients")

    __table_args__ = (
        enum_check(
            "status", ("assigned", "started", "completed"), name="status_valid"
        ),
        CheckConstraint(
            "(status = 'completed') = (completed_at IS NOT NULL)",
            name="completed_at_matches_status",
        ),
        CheckConstraint("score IS NULL OR score BETWEEN 0 AND 100", name="score_range"),
        Index("ix_assignment_user_user_id_status", "user_id", "status"),
    )
