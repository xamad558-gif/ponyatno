"""Request and response shapes of the admin API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["student", "teacher", "editor", "admin"]
UiLang = Literal["ar", "en", "fr", "ru"]
ExplainLang = Literal["ar", "en", "fr"]
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class AdminAccount(BaseModel):
    """What an administrator sees of an account. Never the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    can_review_content: bool
    native_lang: str
    ui_lang: str
    explain_lang: str
    created_at: datetime


class AccountList(BaseModel):
    total: int
    items: list[AdminAccount]


class CreateAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254, pattern=EMAIL)
    full_name: str = Field(min_length=1, max_length=120)
    role: Role
    password: str = Field(min_length=8, max_length=128)
    # A student's explanation language; an editor's too (what they review).
    # Teachers and administrators work in Russian (МП-1) unless ui_lang says otherwise.
    explain_lang: ExplainLang = "ar"
    ui_lang: UiLang | None = None
    native_lang: str = Field(default="ru", pattern=r"^[a-z]{2,3}$")


class NewPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=8, max_length=128)


class RoleCount(BaseModel):
    active: int = 0
    inactive: int = 0


class Overview(BaseModel):
    accounts: dict[str, RoleCount]
    lessons_published: int
    groups_active: int
