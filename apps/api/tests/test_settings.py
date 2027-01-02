import pytest
from pydantic import ValidationError

from questbank.settings import Settings


def test_reads_values_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5432/questbank")
    monkeypatch.setenv("TOKEN_KEY", "test-secret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.database_url.endswith("@db:5432/questbank")
    assert settings.token_key and settings.token_key.get_secret_value() == "test-secret"


def test_secrets_are_hidden_when_printed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5432/questbank")
    monkeypatch.setenv("TOKEN_KEY", "test-secret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert "test-secret" not in repr(settings)


def test_missing_setting_fails_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("TOKEN_KEY", "test-secret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]
