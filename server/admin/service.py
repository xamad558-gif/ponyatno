"""What an administrator may do with accounts.

Every change is written to the ``ponyatno.admin`` log with who did it to whom;
a password never is. An administrator cannot switch their own account off, so
the platform is never left without one by accident.
"""

from __future__ import annotations

import logging

from argon2 import PasswordHasher
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..core.errors import ApiError
from ..core.models import UserAccount
from ..content.models.curriculum import Lesson
from ..learner.models.workspace import StudyGroup
from .schemas import CreateAccount, Overview, RoleCount

log = logging.getLogger("ponyatno.admin")
hasher = PasswordHasher()
ROLES = ("student", "teacher", "editor", "admin")
# The lessons' author in the seed: a system account that can never sign in
# (its hash is "!"). It is not a person, so the administrator does not see it.
SYSTEM_EMAILS = ("content-seed@ponyatno.local",)
people = UserAccount.email.not_in(SYSTEM_EMAILS)


def _account(session: Session, account_id: int) -> UserAccount:
    row = session.get(UserAccount, account_id)
    if row is None or row.email in SYSTEM_EMAILS:
        raise ApiError(404, "not_found", "No such account.")
    return row


def overview(session: Session) -> Overview:
    counts = {role: RoleCount() for role in ROLES}
    for role, active, n in session.execute(
        select(UserAccount.role, UserAccount.is_active, func.count()).where(people)
        .group_by(UserAccount.role, UserAccount.is_active)
    ):
        if active:
            counts[role].active = n
        else:
            counts[role].inactive = n
    lessons = session.scalar(select(func.count()).select_from(Lesson).where(Lesson.status == "published"))
    groups = session.scalar(select(func.count()).select_from(StudyGroup).where(StudyGroup.is_active.is_(True)))
    return Overview(accounts=counts, lessons_published=lessons or 0, groups_active=groups or 0)


def list_accounts(
    session: Session, *, role: str | None, q: str | None, active: bool | None, limit: int, offset: int
) -> tuple[int, list[UserAccount]]:
    query = select(UserAccount).where(people)
    if role:
        query = query.where(UserAccount.role == role)
    if active is not None:
        query = query.where(UserAccount.is_active.is_(active))
    if q:
        like = f"%{q.strip().lower()}%"
        query = query.where(or_(func.lower(UserAccount.email).like(like), func.lower(UserAccount.full_name).like(like)))
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = session.scalars(query.order_by(UserAccount.id.desc()).limit(limit).offset(offset)).all()
    return total, list(rows)


def create_account(session: Session, admin: UserAccount, data: CreateAccount) -> UserAccount:
    email = data.email.strip()
    taken = session.scalar(select(UserAccount.id).where(func.lower(UserAccount.email) == email.lower()))
    if taken is not None:
        raise ApiError(409, "email_taken", "An account with this e-mail already exists.")
    if data.role == "student":
        explain, ui = data.explain_lang, data.ui_lang or data.explain_lang
        if ui == "ru":
            raise ApiError(422, "invalid_language", "A student's interface is in their own language, not Russian.")
    elif data.role == "editor":
        explain, ui = data.explain_lang, data.ui_lang or "ru"
    else:
        # Teachers and administrators: Russian interface and explanations (МП-1).
        explain, ui = "ru", data.ui_lang or "ru"
    row = UserAccount(
        email=email,
        password_hash=hasher.hash(data.password),
        full_name=data.full_name.strip(),
        role=data.role,
        can_review_content=data.role == "editor",
        native_lang=data.native_lang,
        ui_lang=ui,
        explain_lang=explain,
    )
    session.add(row)
    session.flush()
    log.info("admin %s created account %s (%s)", admin.id, row.id, row.role)
    return row


def set_active(session: Session, admin: UserAccount, account_id: int, active: bool) -> UserAccount:
    row = _account(session, account_id)
    if row.id == admin.id and not active:
        raise ApiError(409, "cannot_deactivate_self", "An administrator cannot switch their own account off.")
    row.is_active = active
    session.flush()
    log.info("admin %s %s account %s", admin.id, "activated" if active else "deactivated", row.id)
    return row


def set_password(session: Session, admin: UserAccount, account_id: int, password: str) -> None:
    row = _account(session, account_id)
    row.password_hash = hasher.hash(password)
    session.flush()
    log.info("admin %s set a new password for account %s", admin.id, row.id)
