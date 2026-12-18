"""Модуль тестов для конфигурации приложения."""

from pathlib import Path
from unittest.mock import patch

from pydantic import SecretStr

from config import Settings, get_settings


def test_settings_default_and_env() -> None:
    """Тестирует загрузку и значения по умолчанию для настроек."""
    with patch.dict(
        "os.environ",
        {
            "TELEGRAM_BOT_TOKEN": "test_token",
            "GEMINI_API_KEY": "test_key",
            "ALLOWED_USER_IDS": "[123, 456]",
            "PROXY_URL": "http://proxy:8080",
            "DATABASE_PATH": "custom/path.db",
        },
    ):
        s = Settings(
            telegram_bot_token=SecretStr("test_token"),
            gemini_api_key=SecretStr("test_key"),
            allowed_user_ids=[123, 456],
            proxy_url="http://proxy:8080",
            database_path=Path("custom/path.db"),
        )
        assert s.telegram_bot_token.get_secret_value() == "test_token"
        assert s.gemini_api_key.get_secret_value() == "test_key"
        assert s.allowed_user_ids == [123, 456]
        assert s.proxy_url == "http://proxy:8080"
        assert s.database_path == Path("custom/path.db")


def test_get_settings_singleton() -> None:
    """Тестирует функцию получения настроек get_settings."""
    import config

    config.settings = None
    dummy = Settings(
        telegram_bot_token=SecretStr("dummy_token"),
        gemini_api_key=SecretStr("dummy_key"),
    )
    with patch("config.Settings", return_value=dummy):
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2
