from app.config import Settings


def settings(**overrides) -> Settings:
    values = {
        "TELEGRAM_BOT_TOKEN": "123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        "TELEGRAM_CHANNEL_ID": -1001234567890,
        "ALLOWED_TELEGRAM_USER_IDS": 42,
        "DEEPSEEK_API_KEY": "test",
        "DATABASE_URL": "postgresql+asyncpg://user:pass@localhost/db",
    }
    values.update(overrides)
    return Settings(**values)


def test_single_allowed_user_id() -> None:
    assert settings().allowed_telegram_user_ids == frozenset({42})


def test_multiple_allowed_user_ids() -> None:
    configured = settings(ALLOWED_TELEGRAM_USER_IDS="42, 84")
    assert configured.allowed_telegram_user_ids == frozenset({42, 84})
