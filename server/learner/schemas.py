"""Request and response shapes of the learner API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    account: Account
