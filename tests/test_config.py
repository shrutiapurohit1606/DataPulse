"""Tests for environment-backed application settings."""

from pathlib import Path

import pytest

from datapulse.config import Settings


def test_settings_load_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Environment variables override the default application settings."""
    monkeypatch.setenv("DATAPULSE_APP_NAME", "DataPulse Test")
    monkeypatch.setenv("DATAPULSE_ENVIRONMENT", "TESTING")
    monkeypatch.setenv("DATAPULSE_LOG_LEVEL", "debug")

    settings = Settings(_env_file=None)

    assert settings.app_name == "DataPulse Test"
    assert settings.environment == "testing"
    assert settings.log_level == "DEBUG"


def test_settings_load_from_env_file(tmp_path: Path) -> None:
    """A provided .env file supplies settings when environment values are absent."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DATAPULSE_APP_NAME=Local DataPulse\n"
        "DATAPULSE_ENVIRONMENT=staging\n"
        "DATAPULSE_LOG_LEVEL=warning\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.app_name == "Local DataPulse"
    assert settings.environment == "staging"
    assert settings.log_level == "WARNING"


def test_settings_have_safe_defaults() -> None:
    """Defaults provide local development configuration without credentials."""
    settings = Settings(_env_file=None)

    assert settings.app_name == "DataPulse"
    assert settings.environment == "development"
    assert settings.log_level == "INFO"

