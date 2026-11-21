"""Learner API: accounts, practice attempts and progress.

The role inside the token is a hint for the client only. Every request reads
the account again (``get_current_user``), so a role change or a switched-off
account takes effect at once, not when the token expires.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from ..core.auth import get_current_user, require_roles
from ..core.db import get_session
from ..core.models import UserAccount
from ..core.settings import Settings, get_settings
from .schemas import (
    Account, AnswerRequest, AnswerResult, AttemptFinished, AttemptStarted,
    LoginRequest, RegisterRequest, StartAttempt, TokenResponse,
)
from .services import accounts, attempts, progress

auth = APIRouter(prefix="/api/v1/auth", tags=["auth"])
me_router = APIRouter(prefix="/api/v1/me", tags=["me"])
student_only = require_roles("student")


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


# --- practice attempts (students only) -------------------------------------------

@me_router.post("/attempts", response_model=AttemptStarted, status_code=status.HTTP_201_CREATED)
def start_attempt(
    data: StartAttempt,
    user: UserAccount = Depends(student_only),
    session: Session = Depends(get_session),
) -> AttemptStarted:
    attempt = attempts.start(session, user, data.lesson_id)
    result = AttemptStarted(attempt_id=attempt.id, lesson_id=attempt.lesson_id, lesson_revision=attempt.lesson_revision)
    session.commit()
    return result


@me_router.post("/attempts/{attempt_id}/answers", response_model=AnswerResult)
def answer(
    attempt_id: int,
    data: AnswerRequest,
    user: UserAccount = Depends(student_only),
    session: Session = Depends(get_session),
) -> AnswerResult:
    result = attempts.answer(session, user, attempt_id, data.client_token, data.exercise_id, data.answer, data.item_instance_id)
    session.commit()
    return AnswerResult(**result)


@me_router.post("/attempts/{attempt_id}/finish", response_model=AttemptFinished)
def finish(
    attempt_id: int,
    user: UserAccount = Depends(student_only),
    session: Session = Depends(get_session),
) -> AttemptFinished:
    result = attempts.finish(session, user, attempt_id)
    session.commit()
    return AttemptFinished(**result)


# --- progress and error analysis (the student's own) -----------------------------

@me_router.get("/progress")
def my_progress(user: UserAccount = Depends(student_only), session: Session = Depends(get_session)) -> dict[str, Any]:
    return progress.course_progress(session, user)


@me_router.get("/errors")
def my_errors(user: UserAccount = Depends(student_only), session: Session = Depends(get_session)) -> dict[str, Any]:
    return {
        "window_days": progress.WINDOW_DAYS, "min_answers": progress.MIN_ANSWERS,
        "topics": progress.error_stats(session, [user.id], user.explain_lang),
    }
