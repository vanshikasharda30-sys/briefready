"""Runtime configuration. Every credential comes from the environment."""

from functools import lru_cache
from typing import Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

URL_FORMAT = "postgresql://USER:PASSWORD@HOST:5432/DATABASE"


def parse_database_url(raw: str, password: str = "") -> URL:
    """Accept the URLs hosting providers hand out. Messages never repeat the value: it holds a password."""
    value = raw.strip()
    if value.startswith("DATABASE_URL="):
        value = value.removeprefix("DATABASE_URL=").strip()
    if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1].strip()
    if not value:
        raise ValueError(f"DATABASE_URL is empty. Expected {URL_FORMAT}")
    scheme, found, rest = value.partition("://")
    if not found or scheme not in ("postgres", "postgresql", "postgresql+psycopg"):
        raise ValueError(f"DATABASE_URL must start with postgresql:// and look like {URL_FORMAT}")
    # A host cannot contain "@", so any earlier one belongs to an unencoded password.
    credentials, at, address = rest.rpartition("@")
    try:
        url = make_url("postgresql+psycopg://" + credentials.replace("@", "%40") + at + address)
    except (ArgumentError, ValueError):
        raise ValueError(f"DATABASE_URL could not be read. Expected {URL_FORMAT}") from None
    if password:
        url = url.set(password=password)
    if not (url.username and url.host and url.database):
        raise ValueError(f"DATABASE_URL has no user, host or database name. Expected {URL_FORMAT}")
    if (url.password or "").strip("[]").upper().replace("_", "-") == "YOUR-PASSWORD":
        raise ValueError(
            "DATABASE_URL still contains the [YOUR-PASSWORD] placeholder. "
            "Replace it, or put the real password in DATABASE_PASSWORD.")
    if url.host.endswith(".pooler.supabase.com") and "." not in url.username:
        raise ValueError(
            "The Supabase pooler needs the user name postgres.PROJECT_REF, not postgres. "
            "Copy the Session pooler string from Supabase again.")
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    environment: str = "development"
    database_url: str = "postgresql+psycopg://briefready:briefready@localhost:5432/briefready"
    # Optional. Used as is instead of the password in the URL, so it needs no URL encoding.
    database_password: str = ""
    # Render sets RENDER=true on every service.
    render: bool = False
    cookie_secure: bool = False
    session_days: int = 7
    demo_session_hours: int = 24
    allowed_origins: str = "http://localhost:3000"

    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_model: str = "gpt-5.4-mini"
    openai_timeout_seconds: float = 25.0

    rate_limit_enabled: bool = True

    @field_validator("database_password")
    @classmethod
    def strip_password(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def check_database_url(self) -> Self:
        url = parse_database_url(self.database_url, self.database_password)
        if (self.render or self.environment == "production") and url.host in (None, "localhost", "127.0.0.1", "::1"):
            raise ValueError("DATABASE_URL is missing or points to localhost, where a hosted server has no database.")
        self.database_url = url.render_as_string(hide_password=False)
        return self

    @property
    def ai_configured(self) -> bool:
        return bool(self.openai_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
