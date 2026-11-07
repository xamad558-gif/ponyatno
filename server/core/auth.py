"""Checking a token. Issuing one belongs to ``/auth/*`` in the learner subsystem.

Every failure answers the same 401: telling a caller whether the signature, the
expiry or the account was wrong helps only an attacker.
"""

from __future__ import annotations

from collections.abc import Callable

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

import server.models  # noqa: F401 — relationships need every table registered

from .db import get_session
from .errors import ApiError
from .models import UserAccount
from .settings import Settings, get_settings

bearer = HTTPBearer(auto_error=False)


def _unauthorized() -> ApiError:
    return ApiError(
        401,
        "unauthorized",
        "Authentication is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _user_id(token: str, settings: Settings) -> int:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
        return int(claims["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError) as exc:
        raise _unauthorized() from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> UserAccount:
    if credentials is None:
        raise _unauthorized()
    user = session.get(UserAccount, _user_id(credentials.credentials, settings))
    if user is None or not user.is_active:
        raise _unauthorized()
    return user


def require_roles(*roles: str) -> Callable[..., UserAccount]:
    def dependency(user: UserAccount = Depends(get_current_user)) -> UserAccount:
        if user.role not in roles:
            raise ApiError(403, "forbidden", "This role may not do that.")
        return user

    return dependency
