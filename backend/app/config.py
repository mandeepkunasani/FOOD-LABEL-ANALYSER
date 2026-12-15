"""Application settings, loaded from environment variables (and a local .env file)."""
from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://foodde:foodde@localhost:5432/foodde"
    cors_origins: str = "http://localhost:5173"

    jwt_secret: str = Field(default="", min_length=0)
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # AI
    ai_provider: Literal["gemini", "fake"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    # Tried in order if the primary model is unavailable for your key/region.
    gemini_fallback_models: str = "gemini-3.5-flash,gemini-3.6-flash"
    ai_timeout_seconds: int = 60

    # Limits
    max_upload_mb: int = 8
    scan_daily_limit: int = 50
    chat_daily_limit: int = 200

    @model_validator(mode="after")
    def _check(self) -> "Settings":
        # Render/Heroku give postgres:// URLs; SQLAlchemy needs the driver in the scheme.
        for prefix in ("postgres://", "postgresql://"):
            if self.database_url.startswith(prefix):
                self.database_url = "postgresql+psycopg://" + self.database_url[len(prefix):]
        if len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must be set and at least 32 characters long")
        if self.ai_provider == "gemini" and not self.gemini_api_key:
            raise ValueError(
                "GEMINI_API_KEY is required. Create one at https://aistudio.google.com/apikey "
                "(AI_PROVIDER=fake exists only for automated tests)."
            )
        if self.env == "production" and self.ai_provider == "fake":
            raise ValueError("AI_PROVIDER=fake is not allowed in production")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def gemini_models(self) -> list[str]:
        extra = [m.strip() for m in self.gemini_fallback_models.split(",") if m.strip()]
        return [self.gemini_model, *[m for m in extra if m != self.gemini_model]]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
