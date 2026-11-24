"""The first administrator. Nobody can make themselves one from the site.

    ADMIN_PASSWORD=... python -m server.admin.create admin@example.org "Name" [--ui ar]

The password is read from the environment so it never lands in the shell
history. Running it again for the same e-mail updates that administrator; it
never turns another role's account into an administrator.
"""

from __future__ import annotations

import argparse
import os

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.models import UserAccount
from .service import hasher

LANGS = ("ar", "en", "fr", "ru")


def create_admin(session: Session, *, email: str, full_name: str, password: str, ui_lang: str = "ru") -> UserAccount:
    if len(password) < 8:
        raise ValueError("the password needs at least 8 characters")
    if ui_lang not in LANGS:
        raise ValueError(f"ui_lang must be one of {', '.join(LANGS)}")
    row = session.scalars(select(UserAccount).where(func.lower(UserAccount.email) == email.lower())).first()
    if row is None:
        row = UserAccount(email=email, native_lang="ru", explain_lang="ru")
        session.add(row)
    elif row.role != "admin":
        raise ValueError(f"{email} already belongs to a {row.role}; use another e-mail")
    row.full_name = full_name
    row.password_hash = hasher.hash(password)
    row.role = "admin"
    row.ui_lang = ui_lang
    row.is_active = True
    session.flush()
    return row


def main() -> None:
    from ..core.db import get_engine

    parser = argparse.ArgumentParser(description="Create or update an administrator.")
    parser.add_argument("email")
    parser.add_argument("full_name")
    parser.add_argument("--ui", default="ru", choices=LANGS, help="interface language (default ru)")
    args = parser.parse_args()
    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        parser.error("set ADMIN_PASSWORD in the environment")
    with Session(get_engine()) as session:
        row = create_admin(session, email=args.email, full_name=args.full_name, password=password, ui_lang=args.ui)
        session.commit()
        print(f"administrator {row.id} {row.email}: ready")


if __name__ == "__main__":
    main()
