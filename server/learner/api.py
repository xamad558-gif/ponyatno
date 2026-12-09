"""Learner API: accounts, practice attempts, progress, groups, homework and review.

The role inside the token is a hint for the client only. Every request reads
the account again (``get_current_user``), so a role change or a switched-off
account takes effect at once, not when the token expires.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from ..core.auth import get_current_user, require_roles
from ..core.db import get_session
from ..core.errors import ApiError
from ..core.models import UserAccount
from ..core.settings import Settings, get_settings
from ..content.services import question_bank as bank
from .schemas import (
    Account, AccountUpdate, AnswerRequest, AnswerResult, AssignmentCreate, AttemptFinished, AttemptStarted,
    ConfirmEmailRequest, GroupCreate, InviteCreate, JoinRequest, LoginRequest, QuizAnswerRequest, RegisterRequest,
    ResendRequest, ReviewRequest, StartAttempt, TokenResponse, VerificationSent,
)
from .services import accounts, assignments, attempts, groups, mail, progress, quizzes, unit_tests
from .services.review_card import ReviewCardService

auth = APIRouter(prefix="/api/v1/auth", tags=["auth"])
me_router = APIRouter(prefix="/api/v1/me", tags=["me"])
groups_router = APIRouter(prefix="/api/v1/groups", tags=["groups"])
student_only = require_roles("student")
teacher_only = require_roles("teacher")


def _token_response(account: UserAccount, settings: Settings) -> TokenResponse:
    token, ttl = accounts.issue_token(account, settings)
    return TokenResponse(access_token=token, expires_in=ttl, account=Account.model_validate(account))


# One letter per account per minute: the resend button cannot be used to
# flood a mailbox. Kept in memory; the service runs as one process.
RESEND_PAUSE_SECONDS = 60
_last_sent: dict[int, float] = {}


def _send_confirmation(account: UserAccount, request: Request, settings: Settings) -> None:
    base = (settings.public_url or str(request.base_url)).rstrip("/")
    link = f"{base}/verify-email?token={accounts.email_token(account, settings)}"
    _last_sent[account.id] = time.monotonic()
    mail.send_confirmation(settings, email=account.email, name=account.full_name,
                           lang=account.ui_lang or account.explain_lang, link=link)


@auth.post("/register", response_model=TokenResponse | VerificationSent, status_code=status.HTTP_201_CREATED)
def register(
    data: RegisterRequest,
    request: Request,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> TokenResponse | VerificationSent:
    account = accounts.register(session, data, settings)
    if accounts.needs_confirmation(account, settings):
        session.commit()
        _send_confirmation(account, request, settings)
        return VerificationSent(email=account.email)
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
    if accounts.needs_confirmation(account, settings):
        # Only after the right password, so this does not reveal which
        # e-mails have accounts.
        raise ApiError(403, "email_not_verified", "Confirm your e-mail first: open the link we sent.")
    response = _token_response(account, settings)
    session.commit()
    return response


@auth.post("/verify-email", response_model=TokenResponse)
def verify_email(
    data: ConfirmEmailRequest,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Opening the link confirms the address and signs the student in."""
    account = accounts.confirm_email(session, data.token, settings)
    response = _token_response(account, settings)
    session.commit()
    return response


@auth.post("/resend-verification", status_code=status.HTTP_202_ACCEPTED)
def resend_verification(
    data: ResendRequest,
    request: Request,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Send the letter again. The answer is the same whatever the e-mail, so
    it does not tell which addresses have accounts."""
    account = accounts.find_by_email(session, data.email)
    if account is not None and account.is_active and accounts.needs_confirmation(account, settings):
        last = _last_sent.get(account.id)
        if last is None or time.monotonic() - last >= RESEND_PAUSE_SECONDS:
            _send_confirmation(account, request, settings)
    return {"status": "accepted"}


@auth.get("/me", response_model=Account)
def me(user: UserAccount = Depends(get_current_user)) -> Account:
    return Account.model_validate(user)


@auth.patch("/me", response_model=Account)
def update_me(
    data: AccountUpdate,
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Account:
    account = accounts.update_languages(session, user, data)
    result = Account.model_validate(account)
    session.commit()
    return result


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


@me_router.get("/groups")
def my_groups(user: UserAccount = Depends(student_only), session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return groups.list_for_student(session, user)


@me_router.delete("/groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def leave_group(group_id: int, user: UserAccount = Depends(student_only), session: Session = Depends(get_session)) -> Response:
    groups.leave(session, user, group_id)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- groups: teachers create and read, students join ------------------------------

@groups_router.post("/join")
def join_group(data: JoinRequest, user: UserAccount = Depends(student_only), session: Session = Depends(get_session)) -> dict[str, Any]:
    result = groups.join(session, user, data.code)
    session.commit()
    return result


@groups_router.post("", status_code=status.HTTP_201_CREATED)
def create_group(data: GroupCreate, user: UserAccount = Depends(teacher_only), session: Session = Depends(get_session)) -> dict[str, Any]:
    group = groups.create(session, user, data.name)
    result = {"id": group.id, "name": group.name, "members": 0}
    session.commit()
    return result


@groups_router.get("")
def list_groups(user: UserAccount = Depends(teacher_only), session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return groups.list_for_teacher(session, user)


@groups_router.post("/{group_id}/invites", status_code=status.HTTP_201_CREATED)
def create_invite(group_id: int, data: InviteCreate, user: UserAccount = Depends(teacher_only),
                  session: Session = Depends(get_session)) -> dict[str, Any]:
    result = groups.create_invite(session, user, group_id, data.max_uses, data.days)
    session.commit()
    return result


@groups_router.get("/{group_id}/report")
def group_report(group_id: int, user: UserAccount = Depends(teacher_only), session: Session = Depends(get_session)) -> dict[str, Any]:
    return groups.report(session, user, group_id)


@groups_router.delete("/{group_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def remove_member(group_id: int, user_id: int, user: UserAccount = Depends(teacher_only),
                  session: Session = Depends(get_session)) -> Response:
    groups.remove_member(session, user, group_id, user_id)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@groups_router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def archive_group(group_id: int, user: UserAccount = Depends(teacher_only), session: Session = Depends(get_session)) -> Response:
    groups.archive(session, user, group_id)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- homework: teachers set it, students do it --------------------------------------

@groups_router.post("/{group_id}/assignments", status_code=status.HTTP_201_CREATED)
def create_assignment(group_id: int, data: AssignmentCreate, user: UserAccount = Depends(teacher_only),
                      session: Session = Depends(get_session)) -> dict[str, Any]:
    result = assignments.create(session, user, group_id, data)
    session.commit()
    return result


@groups_router.get("/{group_id}/assignments")
def group_assignments(group_id: int, user: UserAccount = Depends(teacher_only),
                      session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return assignments.list_for_teacher(session, user, group_id)


@groups_router.delete("/{group_id}/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT,
                      response_class=Response)
def delete_assignment(group_id: int, assignment_id: int, user: UserAccount = Depends(teacher_only),
                      session: Session = Depends(get_session)) -> Response:
    assignments.delete(session, user, group_id, assignment_id)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@me_router.get("/units/{topic_id}/test")
def unit_test_status(topic_id: int, user: UserAccount = Depends(student_only),
                     session: Session = Depends(get_session)) -> dict[str, Any]:
    if bank.unit_title(session, topic_id) is None:
        raise ApiError(404, "unit_not_found", "Unit not found.")
    return {"title": bank.unit_title(session, topic_id), **unit_tests.status(session, user, topic_id)}


@me_router.post("/units/{topic_id}/test")
def start_unit_test(topic_id: int, user: UserAccount = Depends(student_only),
                    session: Session = Depends(get_session)) -> dict[str, Any]:
    result = unit_tests.start(session, user, topic_id)
    session.commit()
    return result


@me_router.get("/assignments")
def my_assignments(user: UserAccount = Depends(student_only), session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return assignments.list_for_student(session, user)


@me_router.post("/assignments/{assignment_id}/quiz")
def start_quiz(assignment_id: int, user: UserAccount = Depends(student_only),
               session: Session = Depends(get_session)) -> dict[str, Any]:
    result = quizzes.start(session, user, assignment_id)
    session.commit()
    return result


@me_router.post("/quiz-attempts/{attempt_id}/answers")
def quiz_answer(attempt_id: int, data: QuizAnswerRequest, user: UserAccount = Depends(student_only),
                session: Session = Depends(get_session)) -> dict[str, Any]:
    result = quizzes.answer(session, user, attempt_id, data.client_token, data.question_id, data.answer)
    session.commit()
    return result


@me_router.post("/quiz-attempts/{attempt_id}/finish")
def quiz_finish(attempt_id: int, user: UserAccount = Depends(student_only),
                session: Session = Depends(get_session)) -> dict[str, Any]:
    result = quizzes.finish(session, user, attempt_id)
    session.commit()
    return result


# --- spaced review of words -----------------------------------------------------------

def _card(card, word: dict[str, Any] | None) -> dict[str, Any]:
    return {"id": card.id, "type": card.card_type, "due_at": card.due_at, "repetitions": card.repetitions,
            "interval_days": card.interval_days, "word": word}


@me_router.get("/review")
def my_review(user: UserAccount = Depends(student_only), session: Session = Depends(get_session)) -> dict[str, Any]:
    service = ReviewCardService(session)
    due = service.due(user)
    words = bank.words(session, [c.lexeme_id for c in due if c.lexeme_id], user.explain_lang, user.fallback_lang)
    due_now, total, next_due = service.counts(user)
    return {"due_count": due_now, "total": total, "next_due_at": next_due,
            "cards": [_card(c, words.get(c.lexeme_id)) for c in due]}


@me_router.post("/review/{card_id}")
def review_card(card_id: int, data: ReviewRequest, user: UserAccount = Depends(student_only),
                session: Session = Depends(get_session)) -> dict[str, Any]:
    card = ReviewCardService(session).review(user, card_id, data.grade)
    assignments.words_reviewed(session, user)
    result = _card(card, None)
    session.commit()
    return result
