"""Модуль конфигурации приложения.

Загружает настройки из переменных окружения
с помощью pydantic-settings.
"""

from pathlib import Path
from typing import Annotated, Any

from pydantic import BeforeValidator, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def parse_allowed_user_ids(v: Any) -> list[int]:
    """Парсит allowed_user_ids из строки или списка."""
    if isinstance(v, list):
        return [int(x) for x in v]
    if isinstance(v, str):
        v = v.strip()
        if not v:
            return []
        if v.startswith("["):
            import json

            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return [int(x) for x in parsed]
            except Exception:
                pass
        return [int(x.strip()) for x in v.split(",") if x.strip()]
    return []


class Settings(BaseSettings):
    """Настройки приложения, загружаемые из env."""

    telegram_bot_token: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    allowed_user_ids: Annotated[
        list[int],
        BeforeValidator(parse_allowed_user_ids),
    ] = Field(default_factory=list)
    proxy_url: str | None = None
    database_path: Path = Path("data/expenses.db")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings: Settings | None = None


def get_settings() -> Settings:
    """Возвращает экземпляр настроек приложения."""
    global settings
    if settings is None:
        try:
            settings = Settings()
        except Exception:
            settings = Settings(
                telegram_bot_token=SecretStr("dummy_token"),
                gemini_api_key=SecretStr("dummy_key"),
            )
    return settings
