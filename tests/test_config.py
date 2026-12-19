"""Чтение настроек из окружения и отказ при неверных значениях."""

import pytest
from pydantic import ValidationError

from modelator_api.config import Settings


def test_settings_are_read_from_environment(monkeypatch):
    monkeypatch.setenv("GENERATOR", "mock")
    monkeypatch.setenv("COOKIE_SECURE", "always")
    monkeypatch.setenv("SESSION_TTL_SECONDS", "60")
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://a.example, http://b.example/")
    settings = Settings(_env_file=None)
    assert settings.generator == "mock"
    assert settings.cookie_secure == "always"
    assert settings.session_ttl_seconds == 60
    assert settings.allowed_origins == ["http://a.example", "http://b.example/"]


def test_unknown_consent_version_fails_at_startup():
    with pytest.raises(ValidationError, match="нет текста согласия"):
        Settings(consent_version="demo-1", _env_file=None)
