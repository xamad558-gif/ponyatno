"""A language reviewer's account: an editor who reads every lesson.

The reviewer opens the course as a student sees it, but nothing is locked:
the lock comes from a student's own progress, and an editor has none. An
editor's answers are checked in the browser and never stored, so the
reviewer leaves no trace in the statistics a teacher reads.

    REVIEWER_PASSWORD=... python -m server.content.reviewer reviewer@example.org "Name" [--explain ar] [--ui ru]

The password is read from the environment so it never lands in the shell
history. Running it again for the same e-mail updates the account.
"""

from __future__ import annotations

import argparse
import os

from argon2 import PasswordHasher
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.models import UserAccount

LANGS = ("ar", "en", "fr", "ru")
hasher = PasswordHasher()


def reviewer(
    session: Session, *, email: str, full_name: str, password: str,
    explain_lang: str = "ar", ui_lang: str = "ru",
) -> UserAccount:
    if len(password) < 8:
        raise ValueError("the password needs at least 8 characters")
    if explain_lang not in LANGS or ui_lang not in LANGS:
        raise ValueError(f"languages must be one of {', '.join(LANGS)}")
    row = session.scalars(
        select(UserAccount).where(func.lower(UserAccount.email) == email.lower())
    ).first()
    if row is None:
        row = UserAccount(email=email, native_lang="ru")
        session.add(row)
    elif row.role != "editor":
        raise ValueError(f"{email} already belongs to a {row.role}; use another e-mail")
    row.full_name = full_name
    row.password_hash = hasher.hash(password)
    row.role = "editor"
    row.can_review_content = True
    row.explain_lang = explain_lang
    row.ui_lang = ui_lang
    row.is_active = True
    session.flush()
    return row


def main() -> None:
    from ..core.db import get_engine

    parser = argparse.ArgumentParser(description="Create or update a language reviewer's account.")
    parser.add_argument("email")
    parser.add_argument("full_name")
    parser.add_argument("--explain", default="ar", choices=LANGS, help="language of the explanations (default ar)")
    parser.add_argument("--ui", default="ru", choices=LANGS, help="language of the interface (default ru)")
    args = parser.parse_args()
    password = os.environ.get("REVIEWER_PASSWORD")
    if not password:
        parser.error("set REVIEWER_PASSWORD in the environment")
    with Session(get_engine()) as session:
        row = reviewer(session, email=args.email, full_name=args.full_name, password=password,
                       explain_lang=args.explain, ui_lang=args.ui)
        session.commit()
        print(f"reviewer {row.id} {row.email}: ready")


if __name__ == "__main__":
    main()
