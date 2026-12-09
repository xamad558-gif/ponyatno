"""Request and response shapes of the learner API."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ExplainLang = Literal["ar", "en", "fr"]
# A light check on purpose: the address is confirmed by use, not by a regex.
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254, pattern=EMAIL)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    role: Literal["student", "teacher"] = "student"
    # ISO 639: any language the student speaks, also one the platform does
    # not teach in yet (ФТ-1, ФТ-11).
    native_lang: str = Field(default="ru", pattern=r"^[a-z]{2,3}$")
    explain_lang: ExplainLang = "en"
    ui_lang: ExplainLang | None = None
    timezone: str = Field(default="Europe/Moscow", max_length=64)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254, pattern=EMAIL)
    password: str = Field(min_length=1, max_length=128)


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    can_review_content: bool
    native_lang: str
    ui_lang: str
    explain_lang: str
    target_lang: str
    fallback_lang: str
    timezone: str


class AccountUpdate(BaseModel):
    """What a student may change in their own account: the languages they see.

    Role, e-mail and the target language stay out of reach: extra fields are refused.
    """

    model_config = ConfigDict(extra="forbid")

    ui_lang: ExplainLang | None = None
    explain_lang: ExplainLang | None = None
    native_lang: str | None = Field(default=None, pattern=r"^[a-z]{2,3}$")


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    account: Account


class VerificationSent(BaseModel):
    """Sign-up while e-mail confirmation is on: no token until the link is opened."""
    status: Literal["verification_sent"] = "verification_sent"
    email: str


class ConfirmEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=10, max_length=2000)


class ResendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254, pattern=EMAIL)


# --- practice attempts ----------------------------------------------------------

class StartAttempt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["practice"] = "practice"
    lesson_id: int = Field(ge=1)


class AttemptStarted(BaseModel):
    attempt_id: int
    lesson_id: int
    lesson_revision: int


class AnswerRequest(BaseModel):
    # extra="ignore": a browser that also sends is_correct is not an error,
    # but the value is dropped here and never reaches the database (Д-28).
    model_config = ConfigDict(extra="ignore")

    client_token: uuid.UUID
    exercise_id: int = Field(ge=1)
    answer: dict[str, Any]
    item_instance_id: uuid.UUID | None = None


class AnswerResult(BaseModel):
    answer_id: int
    is_correct: bool
    error_code: str | None = None
    feedback: str | None = None
    expected: dict[str, Any] | None = None


class AttemptFinished(BaseModel):
    attempt_id: int
    score: int
    correct: int
    total: int


# --- groups ------------------------------------------------------------------------

class GroupCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)


class InviteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_uses: int = Field(default=50, ge=1, le=500)
    days: int = Field(default=14, ge=1, le=90)


class JoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=4, max_length=32)


# --- homework and review --------------------------------------------------------------

class AssignmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["lesson", "quiz", "list"]
    title: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    # lesson and list: the lesson; quiz: a grammar topic or a lesson.
    lesson_id: int | None = Field(default=None, ge=1)
    grammar_code: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_]{1,63}$")
    count: int = Field(default=10, ge=1, le=50)
    seed: int | None = Field(default=None, ge=0, le=2**31)
    due_days: int | None = Field(default=7, ge=1, le=60)
    # Empty: everyone active in the group.
    student_ids: list[int] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def _source(self) -> "AssignmentCreate":
        if self.type in ("lesson", "list") and not self.lesson_id:
            raise ValueError("lesson_id is required")
        if self.type == "quiz" and not (self.grammar_code or self.lesson_id):
            raise ValueError("a quiz needs grammar_code or lesson_id")
        return self


class QuizAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    client_token: uuid.UUID
    question_id: int = Field(ge=1)
    answer: dict[str, Any]


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grade: Literal["again", "hard", "good", "easy"]
