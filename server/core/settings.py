"""Configuration, read from the environment and validated at startup.

A missing or weak secret stops the process when it starts, not on the first
login. There is no default secret on purpose: a default would end up in
production.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=MIN_SECRET_LENGTH)
    jwt_algorithm: str = "HS256"
    jwt_ttl_minutes: int = Field(default=60, ge=5, le=24 * 60)
    # Demo only: lets anyone register as a teacher. Off by default; the secure
    # path (a teacher code issued by an administrator) replaces it later.
    allow_teacher_self_signup: bool = False
    # Comma-separated, because a list in an environment variable needs JSON.
    cors_origins: str = "http://localhost:5173"
    s3_endpoint: str | None = None
    s3_bucket: str = "ponyatno"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    # The built client (web/dist). Set on the server so one process serves
    # the app and the API; unset in development, where Vite serves the client.
    web_dist: str | None = None
    # E-mail confirmation on sign-up. Off by default so a missing mail service
    # never locks students out; turned on where BREVO_API_KEY and MAIL_FROM
    # are set. Without a key the link is written to the log (development).
    require_email_verification: bool = False
    email_link_ttl_hours: int = Field(default=24, ge=1, le=7 * 24)
    brevo_api_key: str | None = None
    mail_from: str | None = None
    mail_from_name: str = "Понятно"
    # Address the confirmation link points to, e.g. https://ponyatno.onrender.com.
    # Unset: taken from the request.
    public_url: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
