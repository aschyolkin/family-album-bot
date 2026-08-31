from __future__ import annotations

from datetime import date
from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=True)

    telegram_bot_token: SecretStr = Field(alias="TELEGRAM_BOT_TOKEN")
    telegram_channel_id: int = Field(alias="TELEGRAM_CHANNEL_ID")
    allowed_telegram_user_ids: frozenset[int] = Field(alias="ALLOWED_TELEGRAM_USER_IDS")

    ai_provider: str = Field(default="deepseek", alias="AI_PROVIDER")
    ai_model: str = Field(default="deepseek-v4-flash-vision-exp", alias="AI_MODEL")
    deepseek_api_key: SecretStr = Field(alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(default="https://api.deepseek.com", alias="DEEPSEEK_BASE_URL")
    ai_timeout_seconds: float = Field(default=90, alias="AI_TIMEOUT_SECONDS", ge=5, le=300)
    ai_max_attempts: int = Field(default=3, alias="AI_MAX_ATTEMPTS", ge=1, le=5)
    ai_max_concurrency: int = Field(default=2, alias="AI_MAX_CONCURRENCY", ge=1, le=8)
    ai_max_queue: int = Field(default=10, alias="AI_MAX_QUEUE", ge=0, le=100)
    ai_queue_timeout_seconds: float = Field(
        default=30,
        alias="AI_QUEUE_TIMEOUT_SECONDS",
        ge=1,
        le=300,
    )
    ai_input_price_per_million: float | None = Field(
        default=None, alias="AI_INPUT_PRICE_PER_MILLION", ge=0
    )
    ai_output_price_per_million: float | None = Field(
        default=None, alias="AI_OUTPUT_PRICE_PER_MILLION", ge=0
    )

    database_url: str = Field(alias="DATABASE_URL")
    child_name: str | None = Field(default=None, alias="CHILD_NAME")
    child_birth_date: date | None = Field(default=None, alias="CHILD_BIRTH_DATE")
    timezone: str = Field(default="Europe/Moscow", alias="TZ")
    humor_level: str = Field(default="medium", alias="HUMOR_LEVEL")
    emoji_enabled: bool = Field(default=True, alias="EMOJI_ENABLED")
    caption_length: str = Field(default="short", alias="CAPTION_LENGTH")
    custom_style_prompt: str | None = Field(default=None, alias="CUSTOM_STYLE_PROMPT")

    media_group_debounce_seconds: float = Field(default=1.5, alias="MEDIA_GROUP_DEBOUNCE_SECONDS")
    max_media_bytes: int = Field(default=50 * 1024 * 1024, alias="MAX_MEDIA_BYTES")
    max_media_group_items: int = Field(default=10, alias="MAX_MEDIA_GROUP_ITEMS")
    video_frame_count: int = Field(default=6, alias="VIDEO_FRAME_COUNT", ge=1, le=12)
    video_processing_timeout: int = Field(default=45, alias="VIDEO_PROCESSING_TIMEOUT", ge=5)
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @field_validator("allowed_telegram_user_ids", mode="before")
    @classmethod
    def parse_allowlist(cls, value: object) -> object:
        if isinstance(value, int):
            return frozenset({value})
        if isinstance(value, str):
            ids = frozenset(int(item.strip()) for item in value.split(",") if item.strip())
            if not ids:
                raise ValueError("ALLOWED_TELEGRAM_USER_IDS must not be empty")
            return ids
        if isinstance(value, list | tuple | set | frozenset):
            ids = frozenset(int(item) for item in value)
            if not ids:
                raise ValueError("ALLOWED_TELEGRAM_USER_IDS must not be empty")
            return ids
        return value

    @field_validator("ai_provider")
    @classmethod
    def supported_provider(cls, value: str) -> str:
        if value.lower() != "deepseek":
            raise ValueError(f"Unsupported AI_PROVIDER: {value}")
        return value.lower()


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
