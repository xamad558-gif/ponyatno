"""Learner API. Phase 1: accounts — register, log in, who am I.

The role inside the token is a hint for the client only. Every request reads
the account again (``get_current_user``), so a role change or a switched-off
account takes effect at once, not when the token expires.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from ..core.auth import get_current_user
from ..core.db import get_session
from ..core.models import UserAccount
from ..core.settings import Settings, get_settings
from .schemas import Account, LoginRequest, RegisterRequest, TokenResponse
from .services import accounts

auth = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _token_response(account: UserAccount, settings: Settings) -> TokenResponse:
    token, ttl = accounts.issue_token(account, settings)
    return TokenResponse(access_token=token, expires_in=ttl, account=Account.model_validate(account))


@auth.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    data: RegisterRequest,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    account = accounts.register(session, data, settings)
    response = _token_response(account, settings)
    session.commit()
    return response


@auth.post("/login", response_model=TokenResponse)
def login(
    data: LoginRequest,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    account = accounts.authenticate(session, data.email, data.password)
    response = _token_response(account, settings)
    session.commit()
    return response


@auth.get("/me", response_model=Account)
def me(user: UserAccount = Depends(get_current_user)) -> Account:
    return Account.model_validate(user)
