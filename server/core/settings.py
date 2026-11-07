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
    # Comma-separated, because a list in an environment variable needs JSON.
    cors_origins: str = "http://localhost:5173"
    s3_endpoint: str | None = None
    s3_bucket: str = "ponyatno"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
