"""Настройки приложения: значения по умолчанию переопределяются переменными окружения."""

from typing import Annotated, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

#: Имя cookie сессии из контракта.
SESSION_COOKIE = "modelator_sid"

#: Тексты согласий по версиям. При регистрации сохраняются версия, текст и время UTC.
CONSENT_TEXTS = {
    "demo-2": (
        "Я согласен на обработку персональных данных и принимаю условия "
        "использования сервиса Modelator."
    ),
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    #: stub — отвечать 501, mock — тестовый 3MF, "module:Class" — настоящий генератор.
    generator: str = "stub"
    #: auto — Secure у cookie ставится при HTTPS.
    cookie_secure: Literal["auto", "always", "never"] = "auto"
    session_ttl_seconds: int = 7 * 24 * 3600
    #: Источники, которым дополнительно разрешены POST-запросы.
    allowed_origins: Annotated[list[str], NoDecode] = []
    #: Лимит тела JSON-запроса (413 выше).
    max_body_bytes: int = 64 * 1024
    #: Лимит размера 3MF, который готов принять бэкенд.
    max_model_bytes: int = 50 * 1024 * 1024
    #: Актуальная версия согласия: другая в регистрации даёт 400 CONSENT_OUTDATED.
    consent_version: str = "demo-2"
    #: Лимит попыток регистрации и входа с одного адреса за окно.
    rate_limit_attempts: int = 10
    rate_limit_window_seconds: int = 60

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """В окружении список идёт одной строкой через запятую."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("consent_version")
    @classmethod
    def _consent_version_has_text(cls, value: str) -> str:
        if value not in CONSENT_TEXTS:
            raise ValueError(f"нет текста согласия для версии {value!r}")
        return value

    @property
    def consent_text(self) -> str:
        return CONSENT_TEXTS[self.consent_version]
