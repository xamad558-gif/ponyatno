"""content group 4/5 — workflow: content_review.

Table 16 of 31. Owner: content subsystem.

``lesson.status`` says where a lesson stands *now*. This table says how it got
there: who reviewed it, when, on which revision, whether they rejected it the
first time and what they wrote.

That history is not decoration. Review by a Russian-language teacher is a
declared part of the project — the developers build the system, the
specialist approves the material — and this table is where that claim becomes
something the system actually records rather than something we assert.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from ...core.base import Base, IdMixin, TimestampMixin
from ...core.constants import ReviewDecision, enum_check


class ContentReview(Base, IdMixin, TimestampMixin):
    __tablename__ = "content_review"

    lesson_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("lesson.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user_account.id", ondelete="RESTRICT"), nullable=False
    )
    # The revision that was reviewed. Without it, an approval from October
    # appears to endorse content edited in December.
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        enum_check("decision", ReviewDecision, name="decision_valid"),
        CheckConstraint("revision >= 1", name="revision_positive"),
        # A rejection without a reason helps no one.
        CheckConstraint(
            "decision <> 'rejected' OR comment IS NOT NULL",
            name="rejection_needs_comment",
        ),
        Index("ix_content_review_lesson_id_created_at", "lesson_id", "created_at"),
        Index("ix_content_review_reviewer_id", "reviewer_id"),
    )
