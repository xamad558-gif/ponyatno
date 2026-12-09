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
from sqlalchemy import func, null, select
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
        # NULL until the student opens the confirmation link; otherwise the
        # server default confirms the address at once. null(), not None: a
        # plain None is left out of the INSERT and the default would win.
        **({"email_verified_at": null()} if settings.require_email_verification else {}),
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


# --- e-mail confirmation ------------------------------------------------------------
# The link carries a signed token, so no table is needed. It names the account
# and the address: if the address changes, an old link stops working.
EMAIL_PURPOSE = "verify_email"


def needs_confirmation(account: UserAccount, settings: Settings) -> bool:
    return settings.require_email_verification and account.email_verified_at is None


def email_token(account: UserAccount, settings: Settings) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(account.id),
        "email": account.email.lower(),
        "purpose": EMAIL_PURPOSE,
        "iat": now,
        "exp": now + timedelta(hours=settings.email_link_ttl_hours),
    }
    return jwt.encode(claims, settings.jwt_secret, settings.jwt_algorithm)


def confirm_email(session: Session, token: str, settings: Settings) -> UserAccount:
    """Mark the address confirmed. Opening the link twice is not an error."""
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise ApiError(400, "link_expired", "The confirmation link has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise ApiError(400, "link_invalid", "The confirmation link is not valid.") from exc
    if claims.get("purpose") != EMAIL_PURPOSE:
        raise ApiError(400, "link_invalid", "The confirmation link is not valid.")
    account = session.get(UserAccount, int(claims["sub"])) if str(claims.get("sub", "")).isdigit() else None
    if account is None or account.email.lower() != claims.get("email") or not account.is_active:
        raise ApiError(400, "link_invalid", "The confirmation link is not valid.")
    if account.email_verified_at is None:
        account.email_verified_at = datetime.now(UTC)
        session.flush()
    return account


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
