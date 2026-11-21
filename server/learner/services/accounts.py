"""Accounts: registration, password check, token issue.

Passwords are stored only as Argon2id hashes (НФТ-7). A failed login gives the
same answer whether the e-mail is unknown, the password wrong or the account
switched off: telling them apart would let anyone probe which e-mails exist.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...core.constants import UserRole
from ...core.errors import ApiError
from ...core.models import UserAccount
from ...core.settings import Settings
from ..schemas import AccountUpdate, RegisterRequest

hasher = PasswordHasher()
# Checked when the e-mail is unknown, so a miss costs as much time as a hit.
_DUMMY_HASH = hasher.hash("not-a-real-password")


def _invalid_credentials() -> ApiError:
    return ApiError(401, "invalid_credentials", "E-mail or password is incorrect.")


def find_by_email(session: Session, email: str) -> UserAccount | None:
    return session.scalars(
        select(UserAccount).where(func.lower(UserAccount.email) == email.lower())
    ).first()


def register(session: Session, data: RegisterRequest, settings: Settings) -> UserAccount:
    if data.role == UserRole.TEACHER and not settings.allow_teacher_self_signup:
        raise ApiError(403, "teacher_signup_disabled", "Teacher accounts are created by an administrator.")
    if find_by_email(session, data.email) is not None:
        raise ApiError(409, "email_taken", "An account with this e-mail already exists.")

    if data.role == UserRole.TEACHER:
        # The teacher's interface is Russian (МП-1); explanations follow it.
        native, ui, explain = data.native_lang, "ru", "ru"
    else:
        native, explain = data.native_lang, data.explain_lang
        ui = data.ui_lang or data.explain_lang

    account = UserAccount(
        email=data.email.strip(),
        password_hash=hasher.hash(data.password),
        full_name=data.full_name.strip(),
        role=data.role,
        native_lang=native,
        ui_lang=ui,
        explain_lang=explain,
        timezone=data.timezone,
    )
    session.add(account)
    session.flush()
    return account


def authenticate(session: Session, email: str, password: str) -> UserAccount:
    account = find_by_email(session, email)
    if account is None:
        try:
            hasher.verify(_DUMMY_HASH, password)
        except VerificationError:
            pass
        raise _invalid_credentials()
    try:
        hasher.verify(account.password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError) as exc:
        # InvalidHashError: accounts that may never log in (the content seed
        # author has the hash "!") end here too.
        raise _invalid_credentials() from exc
    if not account.is_active:
        raise _invalid_credentials()
    if hasher.check_needs_rehash(account.password_hash):
        account.password_hash = hasher.hash(password)
    return account


def issue_token(account: UserAccount, settings: Settings) -> tuple[str, int]:
    ttl = settings.jwt_ttl_minutes * 60
    now = datetime.now(UTC)
    claims = {
        "sub": str(account.id),
        "role": account.role,
        "iat": now,
        "exp": now + timedelta(seconds=ttl),
    }
    return jwt.encode(claims, settings.jwt_secret, settings.jwt_algorithm), ttl


def update_languages(session: Session, account: UserAccount, data: AccountUpdate) -> UserAccount:
    """A student changes the languages of their own account.

    Teachers and editors keep the Russian interface (МП-1), so only students may.
    An empty request is refused: it is almost always a client mistake.
    """
    if account.role != UserRole.STUDENT:
        raise ApiError(403, "forbidden", "Only students choose their interface language.")
    changes = data.model_dump(exclude_none=True)
    if not changes:
        raise ApiError(422, "nothing_to_update", "Send at least one of ui_lang, explain_lang, native_lang.")
    for field, value in changes.items():
        setattr(account, field, value)
    session.flush()
    return account
