"""core — table 1 of 29.

``user_account`` is developed by the learner subsystem but lives in ``core``
because content tables reference it for authorship. That is the single
allowed direction: content → user identity. Content never references
progress, attempts or review data.

``user`` is a reserved word in SQL; ``user_account`` avoids quoting forever.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, IdMixin, TimestampMixin
from .constants import UserRole, enum_check
from .db_types import lang_code


class UserAccount(Base, IdMixin, TimestampMixin):
    __tablename__ = "user_account"

    email: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)

    role: Mapped[str] = mapped_column(Text, nullable=False, default=UserRole.STUDENT)
    # A language teacher may also approve content. One flag is cheaper than a
    # user_role table for the single overlapping case we actually have.
    can_review_content: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    # Any language, not only the ones the platform teaches in: the point of
    # this column is to show which languages students speak, so the team
    # knows which one to add next. ISO 639 code, 2-3 lower-case letters.
    native_lang: Mapped[str] = mapped_column(Text, nullable=False)
    ui_lang: Mapped[str] = mapped_column(lang_code)
    explain_lang: Mapped[str] = mapped_column(lang_code)
    # Fixed to 'ru' in V1 — but read from here, never hardcoded in logic.
    target_lang: Mapped[str] = mapped_column(lang_code, server_default="ru")
    # Used when the translation in explain_lang does not exist yet. The API
    # always announces the substitution (missing_explanations), never hides it.
    fallback_lang: Mapped[str] = mapped_column(lang_code, server_default="en")

    timezone: Mapped[str] = mapped_column(
        Text, nullable=False, server_default="Europe/Moscow"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    # When the owner proved the e-mail is theirs. NULL only for a student who
    # signed up while e-mail confirmation is on and has not opened the link
    # yet. Every other account (made by an administrator, the demo or the
    # seed) is confirmed on creation by the server default.
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, server_default=func.now()
    )

    __table_args__ = (
        # Case-insensitive uniqueness: "Ivan@x.ru" and "ivan@x.ru" are one
        # account. A plain UniqueConstraint would let both in.
        Index("uq_user_account_email_lower", text("lower(email)"), unique=True),
        enum_check("role", UserRole, name="role_valid"),
        CheckConstraint("native_lang ~ '^[a-z]{2,3}$'", name="native_lang_format"),
        # Teachers keep explain_lang = 'ru' (Russian interface); a student
        # must be explained in a language other than the one being studied.
        CheckConstraint(
            "role <> 'student' OR explain_lang <> target_lang",
            name="student_explain_not_target",
        ),
        CheckConstraint("fallback_lang <> target_lang", name="fallback_not_target"),
    )
